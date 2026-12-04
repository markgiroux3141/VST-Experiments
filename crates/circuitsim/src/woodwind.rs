//! The reeds' time loops (docs/WOODWIND_PLAN.md, "The reeds in Rust"; the Python references are
//! `varimu/woodwind/air.py`'s `simulate`, the single reed with its optional vocal tract, and
//! `varimu/woodwind/double_reed.py`'s `simulate`; `varimu/woodwind/reed_rust.py` builds
//! everything here from the same grid and constants, and `tests/test_reed_rust.py` checks this
//! port against them).
//!
//! Per sample, as the references: the bore's flows (wall-loss states), the tone holes' flows
//! (inner mass, Bernoulli separation, the outer mass and radiation, optionally the chimneys'
//! viscous resistance), the tract (single reed), the reed's motion, the pressures and the bell,
//! then the mouthpiece node with the reed's flow solved implicitly. The holes' per-sample
//! constants are computed here from their open areas, by the references' own formulas.

#![allow(clippy::needless_range_loop)] // indexed as the Python references are

use serde::Deserialize;

#[derive(Deserialize)]
pub struct Tube {
    pub dt: f64,
    pub nn: usize,
    pub nh: usize,
    pub nk: usize,
    pub kp: Vec<f64>,
    pub c0: Vec<f64>,
    pub c1: Vec<f64>,
    /// nk x (nn - 1), row-major.
    pub c2: Vec<f64>,
    pub km: Vec<f64>,
    /// Each hole's nodes j, j + 1, its weights there (w_hole) and kp x those (w_inj).
    pub hole_j: Vec<usize>,
    pub hole_w0: Vec<f64>,
    pub hole_w1: Vec<f64>,
    pub hole_inj0: Vec<f64>,
    pub hole_inj1: Vec<f64>,
    pub l_in: Vec<f64>,
    pub hole_b: Vec<f64>,
    /// rho x HOLE_OUTER_CORR, HOLE_LOSS x rho, rho x c.
    pub rho_outer: f64,
    pub loss_rho: f64,
    pub rho_c: f64,
    pub radiation: bool,
    pub viscous: bool,
    pub r_visc: Vec<f64>,
    /// nk x nh, row-major.
    pub rk_h: Vec<f64>,
    pub km_h: Vec<f64>,
    pub kpn: f64,
    pub beta: f64,
    pub den_n: f64,
    pub r_bell: f64,
}

#[derive(Deserialize)]
pub struct SingleReed {
    pub tube: Tube,
    pub opening_m: f64,
    pub w2: f64,
    pub mu: f64,
    pub w2_lay: f64,
    pub g_lay: f64,
    pub damping: f64,
    pub gflow: f64,
    pub h_curl: f64,
    /// The reed rolling onto the lay (`air.REED_ROLL`): below the opening `h_roll` (m) an extra
    /// acceleration `roll` ((h_roll - h) / opening_m)^2; absent or 0: off.
    #[serde(default)]
    pub h_roll: f64,
    #[serde(default)]
    pub roll: f64,
    pub visc: f64,
    pub swept_m2: f64,
    pub tract: Option<TractModel>,
}

#[derive(Deserialize)]
pub struct TractModel {
    pub nt: usize,
    pub kpt: Vec<f64>,
    pub c0: Vec<f64>,
    pub c1: Vec<f64>,
    /// nk x (nt - 1), row-major.
    pub c2: Vec<f64>,
    pub wm: f64,
    pub wr: f64,
    pub wk: f64,
    pub wall_a: Vec<f64>,
    pub k_hold: f64,
    pub glottis_l: f64,
    pub glottis_r: f64,
}

#[derive(Deserialize)]
pub struct DoubleReed {
    pub tube: Tube,
    pub k_s: f64,
    pub contact: f64,
    pub inv_sc2: f64,
    pub recovery_floor: f64,
    pub swept_length_m: f64,
    pub rho: f64,
    /// The measured closure (`double_reed.SIDE_SHARE` / `SIDE_STIFFNESS`): the sides' share of
    /// the opening and their stiffness x k_s; 0 = off, as before.
    #[serde(default)]
    pub side_share: f64,
    #[serde(default)]
    pub side_stiffness: f64,
}

impl Tube {
    pub fn check(&self) -> Result<(), String> {
        let (nn, nh, nk) = (self.nn, self.nh, self.nk);
        let ok = nn >= 3
            && (1..=8).contains(&nk)
            && self.kp.len() == nn
            && self.c0.len() == nn - 1
            && self.c1.len() == nn - 1
            && self.c2.len() == nk * (nn - 1)
            && self.km.len() == nk
            && [
                self.hole_j.len(),
                self.hole_w0.len(),
                self.hole_w1.len(),
                self.hole_inj0.len(),
                self.hole_inj1.len(),
                self.l_in.len(),
                self.hole_b.len(),
            ]
            .iter()
            .all(|&l| l == nh)
            && self.hole_j.iter().all(|&j| j >= 1 && j + 1 < nn - 1)
            && (!self.viscous
                || (self.r_visc.len() == nh
                    && self.rk_h.len() == nk * nh
                    && self.km_h.len() == nk));
        if ok {
            Ok(())
        } else {
            Err("woodwind: the tube's arrays don't match its sizes".into())
        }
    }
}

impl TractModel {
    pub fn check(&self, nk: usize) -> Result<(), String> {
        let nt = self.nt;
        let ok = nt >= 3
            && self.kpt.len() == nt
            && self.c0.len() == nt - 1
            && self.c1.len() == nt - 1
            && self.c2.len() == nk * (nt - 1)
            && self.wall_a.len() == nt;
        if ok {
            Ok(())
        } else {
            Err("woodwind: the tract's arrays don't match its size".into())
        }
    }
}

pub struct Outputs {
    /// n x nh, row-major: each hole's outward flow.
    pub holes: Vec<f64>,
    pub bell: Vec<f64>,
    pub mouthpiece: Vec<f64>,
    /// The single reed's opening (m) or the double reed's flow area (m^2).
    pub reed: Vec<f64>,
    /// The double reed's flow, or the tract's mouth pressure (empty without one).
    pub extra: Vec<f64>,
}

/// The bore's and the holes' state, and the steps both reeds share.
struct State {
    p: Vec<f64>,
    q: Vec<f64>,
    m: Vec<f64>,
    u: Vec<f64>,
    phi: Vec<f64>,
    phi_o: Vec<f64>,
    mh: Vec<f64>,
    inj: Vec<f64>,
    u_bell: f64,
}

impl State {
    fn new(t: &Tube) -> Self {
        State {
            p: vec![0.0; t.nn],
            q: vec![0.0; t.nn - 1],
            m: vec![0.0; t.nk * (t.nn - 1)],
            u: vec![0.0; t.nh],
            phi: vec![0.0; t.nh],
            phi_o: vec![0.0; t.nh],
            mh: vec![0.0; t.nk * t.nh],
            inj: vec![0.0; t.nn],
            u_bell: 0.0,
        }
    }

    /// Flows from the pressures at step i: the cells, then the holes (``area``: this
    /// sample's open areas).
    fn flows(&mut self, t: &Tube, area: &[f64]) {
        let nc = t.nn - 1;
        let nk = t.nk;
        let mut dq = [0.0f64; 8];
        for c in 0..nc {
            let qc = self.q[c];
            for (k, d) in dq.iter_mut().enumerate().take(nk) {
                let mi = &mut self.m[k * nc + c];
                *d = qc - *mi;
                *mi += t.km[k] * *d;
            }
            let mut v = qc * t.c0[c];
            v -= t.c1[c] * (self.p[c + 1] - self.p[c]);
            let mut s = t.c2[c] * dq[0];
            for (k, d) in dq.iter().enumerate().take(nk).skip(1) {
                s += t.c2[k * nc + c] * d;
            }
            v -= s;
            self.q[c] = v;
        }
        let dt = t.dt;
        for h in 0..t.nh {
            let j = t.hole_j[h];
            let ph = t.hole_w0[h] * self.p[j] + t.hole_w1[h] * self.p[j + 1];
            let ah = area[h].max(1e-14);
            let lo = t.rho_outer * t.hole_b[h] / ah;
            let kh = t.loss_rho / (2.0 * ah * ah);
            let li = t.l_in[h];
            let u = self.u[h];
            if t.radiation {
                let gr = 1.0 / (ah / t.rho_c + dt / lo);
                let un = if t.viscous {
                    let mut s = t.rk_h[h] * self.mh[h];
                    for k in 1..t.nk {
                        s += t.rk_h[k * t.nh + h] * self.mh[k * t.nh + h];
                    }
                    let un = (li * u / dt + ph + gr * self.phi_o[h] / lo + s)
                        / (li / dt + kh * u.abs() + gr + t.r_visc[h]);
                    for k in 0..t.nk {
                        let x = &mut self.mh[k * t.nh + h];
                        *x += t.km_h[k] * (un - *x);
                    }
                    un
                } else {
                    (li * u / dt + ph + gr * self.phi_o[h] / lo) / (li / dt + kh * u.abs() + gr)
                };
                self.phi_o[h] += dt * gr * (un - self.phi_o[h] / lo);
                self.u[h] = un;
            } else {
                let lh = li + lo;
                self.phi[h] += dt * ph;
                let un = if t.viscous {
                    let mut s = t.rk_h[h] * self.mh[h];
                    for k in 1..t.nk {
                        s += t.rk_h[k * t.nh + h] * self.mh[k * t.nh + h];
                    }
                    let un = (self.phi[h] + dt * s) / (lh + dt * (kh * u.abs() + t.r_visc[h]));
                    for k in 0..t.nk {
                        let x = &mut self.mh[k * t.nh + h];
                        *x += t.km_h[k] * (un - *x);
                    }
                    un
                } else {
                    self.phi[h] / (lh + dt * kh * u.abs())
                };
                self.phi[h] = lh * un;
                self.u[h] = un;
            }
        }
    }

    /// Pressures to step i + 1 (all but the mouthpiece node) and the bell; returns the bell's
    /// outward flow.
    fn pressures(&mut self, t: &Tube) -> f64 {
        let nn = t.nn;
        for k in 1..nn - 1 {
            self.p[k] -= t.kp[k] * (self.q[k] - self.q[k - 1]);
        }
        self.inj.iter_mut().for_each(|x| *x = 0.0);
        for h in 0..t.nh {
            let j = t.hole_j[h];
            self.inj[j] += t.hole_inj0[h] * self.u[h];
            self.inj[j + 1] += t.hole_inj1[h] * self.u[h];
        }
        for k in 0..nn {
            self.p[k] -= self.inj[k];
        }
        let pn0 = self.p[nn - 1];
        let pn1 = (pn0 + t.kpn * (self.q[nn - 2] - self.u_bell - t.beta * pn0 / 2.0)) / t.den_n;
        let u_bell_new = self.u_bell + t.beta * (pn0 + pn1);
        let bell_out = 0.5 * (self.u_bell + u_bell_new) + pn1 / t.r_bell;
        self.u_bell = u_bell_new;
        self.p[nn - 1] = pn1;
        bell_out
    }
}

/// `air.simulate`'s loop. ``mouth``, ``tongue``: n; ``area``: n x nh, row-major.
pub fn run_single(r: &SingleReed, mouth: &[f64], tongue: &[f64], area: &[f64]) -> Outputs {
    let t = &r.tube;
    let n = mouth.len();
    let nh = t.nh;
    let dt = t.dt;
    let mut st = State::new(t);
    let mut out = Outputs {
        holes: vec![0.0; n * nh],
        bell: vec![0.0; n],
        mouthpiece: vec![0.0; n],
        reed: vec![0.0; n],
        extra: Vec::new(),
    };
    let kp0 = t.kp[0];
    let (mut x, mut x_prev) = (0.0f64, 0.0f64);
    // The tract's state.
    let tr = r.tract.as_ref();
    let nt = tr.map_or(0, |a| a.nt);
    let mut pt = vec![0.0; nt];
    let mut qt = vec![0.0; nt.saturating_sub(1)];
    let mut mt = vec![0.0; t.nk * nt.saturating_sub(1)];
    let mut wv = vec![0.0; nt];
    let mut wy = vec![0.0; nt];
    let mut u_wall = vec![0.0; nt];
    let (mut ug, mut ug_lp) = (0.0f64, 0.0f64);
    if tr.is_some() {
        out.extra = vec![0.0; n];
    }
    for i in 0..n {
        st.flows(t, &area[i * nh..(i + 1) * nh]);
        if let Some(a) = tr {
            let nc = nt - 1;
            let mut dq = [0.0f64; 8];
            for c in 0..nc {
                let qc = qt[c];
                for (k, d) in dq.iter_mut().enumerate().take(t.nk) {
                    let mi = &mut mt[k * nc + c];
                    *d = qc - *mi;
                    *mi += t.km[k] * *d;
                }
                let mut v = qc * a.c0[c];
                v -= a.c1[c] * (pt[c + 1] - pt[c]);
                let mut s = a.c2[c] * dq[0];
                for (k, d) in dq.iter().enumerate().take(t.nk).skip(1) {
                    s += a.c2[k * nc + c] * d;
                }
                v -= s;
                qt[c] = v;
            }
            let (lg, rg) = (a.glottis_l, a.glottis_r);
            ug = (lg * ug / dt + mouth[i] - pt[0] + rg * ug_lp) / (lg / dt + rg);
            ug_lp += a.k_hold * (ug - ug_lp);
            for k in 0..nt {
                wv[k] = (wv[k] + dt / a.wm * (pt[k] - a.wk * wy[k])) / (1.0 + dt * a.wr / a.wm);
                wy[k] += dt * wv[k];
                u_wall[k] = a.wall_a[k] * wv[k];
            }
        }
        // The reed, from the pressure difference at step i.
        let p0 = st.p[0];
        let pm = if tr.is_none() { mouth[i] } else { pt[nt - 1] };
        let tg = tongue[i];
        let mut force = -(pm - p0) / r.mu - r.w2 * x;
        let mut g = r.damping;
        let shut = x + r.opening_m;
        if shut < 0.0 {
            force -= r.w2_lay * shut;
            g += r.g_lay;
        }
        if r.h_curl > 0.0 && shut < r.h_curl {
            let d = (r.h_curl - shut) / r.h_curl;
            force += r.w2_lay * r.h_curl * d * d * d / 3.0;
            g += r.g_lay * d;
        }
        if r.h_roll > 0.0 && shut < r.h_roll {
            let d = (r.h_roll - shut) / r.opening_m;
            force += r.roll * d * d;
        }
        if tg > 0.0 {
            force -= tg * r.w2_lay * shut;
            g += tg * r.g_lay;
        }
        let hg = 0.5 * g * dt;
        let x_new = (2.0 * x - (1.0 - hg) * x_prev + dt * dt * force) / (1.0 + hg);
        let u_swept = -r.swept_m2 * (x_new - x) / dt;
        x_prev = x;
        x = x_new;
        let bell_out = st.pressures(t);
        // The mouthpiece node with the reed's flow, implicit.
        let base = p0 + kp0 * (u_swept - st.q[0]);
        let h = x + r.opening_m;
        let (d, kpm, base_m) = if let Some(a) = tr {
            pt[0] += a.kpt[0] * (ug - qt[0] - u_wall[0]);
            for k in 1..nt - 1 {
                pt[k] -= a.kpt[k] * (qt[k] - qt[k - 1] + u_wall[k]);
            }
            let base_m = pt[nt - 1] + a.kpt[nt - 1] * (qt[nt - 2] - u_wall[nt - 1]);
            (base_m - base, a.kpt[nt - 1], base_m)
        } else {
            (pm - base, 0.0, 0.0)
        };
        let u_reed = if h > 1e-9 && d != 0.0 {
            let gg = r.gflow * h;
            let mut c = kp0 + r.visc / (h * h * h);
            if tr.is_some() {
                c += kpm;
            }
            (2.0 * d.abs() / (c + (c * c + 4.0 * d.abs() / (gg * gg)).sqrt())).copysign(d)
        } else {
            0.0
        };
        st.p[0] = base + kp0 * u_reed;
        if tr.is_some() {
            pt[nt - 1] = base_m - kpm * u_reed;
            out.extra[i] = pt[nt - 1];
        }
        out.holes[i * nh..(i + 1) * nh].copy_from_slice(&st.u);
        out.bell[i] = bell_out;
        out.mouthpiece[i] = st.p[0];
        out.reed[i] = h.max(0.0);
    }
    out
}

/// Per-sample embouchure inputs of the double reed.
pub struct DoubleInputs<'a> {
    pub mouth: &'a [f64],
    pub tongue: &'a [f64],
    pub area: &'a [f64],
    pub w2: &'a [f64],
    pub s0: &'a [f64],
    pub damping: &'a [f64],
    pub smooth: &'a [f64],
    /// The reed's area stiffness per sample (Pa / m^2); None: the model's `k_s`, as before.
    pub k_s: Option<&'a [f64]>,
}

/// `double_reed.simulate`'s loop; ``extra`` is the reed's flow.
pub fn run_double(r: &DoubleReed, inp: &DoubleInputs) -> Outputs {
    let t = &r.tube;
    let n = inp.mouth.len();
    let nh = t.nh;
    let dt = t.dt;
    let mut st = State::new(t);
    let mut out = Outputs {
        holes: vec![0.0; n * nh],
        bell: vec![0.0; n],
        mouthpiece: vec![0.0; n],
        reed: vec![0.0; n],
        extra: vec![0.0; n],
    };
    let kp0 = t.kp[0];
    let mut s = if n > 0 {
        inp.s0[0] * (1.0 - r.side_share)
    } else {
        0.0
    };
    let mut s_prev = s;
    let mut dpc = 0.0f64;
    for i in 0..n {
        st.flows(t, &inp.area[i * nh..(i + 1) * nh]);
        let pm = inp.mouth[i];
        let tg = inp.tongue[i];
        let w2 = inp.w2[i];
        let s0 = inp.s0[i];
        let w2_c = r.contact * w2;
        let g_c = 2.0 * w2_c.sqrt();
        let ks = match inp.k_s {
            Some(k) => k[i],
            None => r.k_s,
        };
        let s0_tip = if r.side_share > 0.0 {
            s0 * (1.0 - r.side_share)
        } else {
            s0
        };
        let mut force = -(w2 / ks) * dpc - w2 * (s - s0_tip);
        let mut g = inp.damping[i];
        if s < 0.0 {
            force -= w2_c * s;
            g += g_c;
        }
        if tg > 0.0 {
            force -= tg * w2_c * s;
            g += tg * g_c;
        }
        let hg = 0.5 * g * dt;
        let s_new = (2.0 * s - (1.0 - hg) * s_prev + dt * dt * force) / (1.0 + hg);
        let u_swept = -r.swept_length_m * (s_new.max(0.0) - s.max(0.0)) / dt;
        s_prev = s;
        s = s_new;
        let bell_out = st.pressures(t);
        let base = st.p[0] + kp0 * (u_swept - st.q[0]);
        let d = pm - base;
        let sm = inp.smooth[i];
        let mut se = if s > 0.0 { s * s / (s + sm * s0) } else { 0.0 };
        if r.side_share > 0.0 {
            // the sides' leak (`double_reed.side_area`), at the last step's pressure difference
            se +=
                (r.side_share * s0 - dpc / (r.side_stiffness * ks)).max(0.0) * (1.0 - tg).max(0.0);
        }
        let qr = if se > 1e-13 && d != 0.0 {
            let inv_s2 = 1.0 / (se * se);
            let gq = if d > 0.0 {
                (inv_s2 - r.inv_sc2).max(r.recovery_floor * inv_s2)
            } else {
                inv_s2
            };
            let aa = 0.5 * r.rho * gq;
            let qr = (2.0 * d.abs() / (kp0 + (kp0 * kp0 + 4.0 * aa * d.abs()).sqrt())).copysign(d);
            dpc = 0.5 * r.rho * qr * qr.abs() * inv_s2;
            qr
        } else {
            dpc = d;
            0.0
        };
        st.p[0] = base + kp0 * qr;
        out.holes[i * nh..(i + 1) * nh].copy_from_slice(&st.u);
        out.bell[i] = bell_out;
        out.mouthpiece[i] = st.p[0];
        out.reed[i] = se.max(0.0);
        out.extra[i] = qr;
    }
    out
}
