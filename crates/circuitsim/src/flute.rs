//! The flute's time loop (docs/FLUTE_PLAN.md; the Python reference is `varimu/woodwind/jet.py`'s
//! `simulate`, which builds everything here from its grid and constants and checks this port
//! against its own loop: `tests/test_flute_rust.py`).
//!
//! Per sample, as the reference: the jet's speed through the lips' channel (implicit, the
//! sealing tongue's throttle), the launch time of the air reaching the edge (`x_conv`), the
//! deflection from the window's velocity history (Lagrange-4 or the edge's average over its
//! interaction length; Fletcher's receptivity as the option), the head's passage (FRONT), the
//! flux's drive `dp_src`; then the bore's cells (boundary-layer loss states), the holes (inner
//! and outer masses, the radiation, the curtain's separation and the pad gap), the window
//! (riser, radiation mass, separation loss and the embouchure's resistance terms) and the
//! foot. The holes' lift-dependent constants come as a table of the lift states that occur
//! (`hole_rows`) and an index per sample.

use serde::Deserialize;

#[derive(Deserialize)]
pub struct FluteModel {
    pub fs: f64,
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
    /// Each hole's nodes j, j + 1 and its weights there (w_hole), and kp x those (w_inj).
    pub hole_j: Vec<usize>,
    pub hole_w0: Vec<f64>,
    pub hole_w1: Vec<f64>,
    pub hole_inj0: Vec<f64>,
    pub hole_inj1: Vec<f64>,
    pub l_in: Vec<f64>,
    pub r_visc: Vec<f64>,
    /// nk x nh, row-major.
    pub rk_h: Vec<f64>,
    pub emb_j: usize,
    pub emb_w0: f64,
    pub emb_w1: f64,
    pub emb_inj0: f64,
    pub emb_inj1: f64,
    pub kpn: f64,
    pub beta: f64,
    pub den_n: f64,
    pub r_foot: f64,
    pub rho_j: f64,
    pub emb_c: f64,
    pub re_k: Vec<f64>,
    pub km_e: Vec<f64>,
    pub k_xi: f64,
    /// The riser: rho x (length + matching), its inner radius and top, rho x the inner terms.
    pub riser_len: f64,
    pub riser_r_in: f64,
    pub riser_r_out: f64,
    pub riser_inner: f64,
    pub alpha_vc: f64,
    /// The vena contracta's factor for ue < 0 (1: symmetric).
    #[serde(default = "one")]
    pub alpha_vc_ratio: f64,
    pub lip_channel_m: f64,
    pub gamma: f64,
    pub alpha_i_h: f64,
    pub dead_m: f64,
    pub b_over_h: f64,
    pub jet_spread: f64,
    pub edge_average: f64,
    pub front: bool,
    pub front_speed: f64,
    pub front_head_h: f64,
    pub front_mean: bool,
    pub channel_stop: bool,
    pub launch: bool,
    pub fletcher: bool,
    pub delta_d_scale: f64,
    pub jet_sign: f64,
    /// The flux's turbulence, x b Uj (0: off).
    #[serde(default)]
    pub jet_noise: f64,
    /// The flux noise weighted by sech^2 of the jet's place at the edge (pulsed).
    #[serde(default)]
    pub jet_noise_pulsed: bool,
    /// The deflection's saturation, x b (0: linear).
    #[serde(default)]
    pub eta_sat: f64,
}

/// Per-sample inputs (all of length n but the hole table: rows x nh each, row-major).
pub struct FluteInputs<'a> {
    pub pm: &'a [f64],
    pub wj: &'a [f64],
    pub hj: &'a [f64],
    pub y0: &'a [f64],
    pub rw: &'a [f64],
    pub face: &'a [f64],
    pub turb: &'a [f64],
    pub nz: &'a [f64],
    pub nzt: &'a [f64],
    pub nf: &'a [f64],
    /// The jet's drive, a scale on its source (ones: as before): how much of the hole's width
    /// the jet covers and the loop's absolute gain (FLUTE_TONE_FABLE.md section 8).
    pub jd: &'a [f64],
    /// Empty: the jet drives; else a pressure source at the window in its place.
    pub drive: &'a [f64],
    pub hole_row: &'a [u32],
    pub l_out: &'a [f64],
    pub g_rad: &'a [f64],
    pub k_hole: &'a [f64],
    pub r_gap: &'a [f64],
}

pub struct FluteOut {
    pub emb: Vec<f64>,
    /// n x nh, row-major.
    pub holes: Vec<f64>,
    pub foot: Vec<f64>,
    pub win: Vec<f64>,
    pub v: Vec<f64>,
    pub eta: Vec<f64>,
    pub uj: Vec<f64>,
    pub front: Vec<f64>,
}

impl FluteModel {
    pub fn check(&self) -> Result<(), String> {
        let (nn, nh, nk) = (self.nn, self.nh, self.nk);
        let ok = self.kp.len() == nn
            && self.c0.len() == nn - 1
            && self.c1.len() == nn - 1
            && self.c2.len() == nk * (nn - 1)
            && self.km.len() == nk
            && [
                &self.hole_w0,
                &self.hole_w1,
                &self.hole_inj0,
                &self.hole_inj1,
                &self.l_in,
                &self.r_visc,
            ]
            .iter()
            .all(|v| v.len() == nh)
            && self.hole_j.len() == nh
            && self.hole_j.iter().all(|&j| j + 1 < nn)
            && self.rk_h.len() == nk * nh
            && self.emb_j + 1 < nn
            && self.re_k.len() == self.km_e.len();
        if ok {
            Ok(())
        } else {
            Err("flute model: inconsistent sizes".into())
        }
    }
}

fn one() -> f64 {
    1.0
}

fn lagrange4(h: &[f64], pos: f64) -> f64 {
    let k = pos.floor() as usize;
    let f = pos - k as f64;
    let (a, b, c, d) = (h[k - 1], h[k], h[k + 1], h[k + 2]);
    -f * (f - 1.0) * (f - 2.0) / 6.0 * a + (f + 1.0) * (f - 1.0) * (f - 2.0) / 2.0 * b
        - (f + 1.0) * f * (f - 2.0) / 2.0 * c
        + (f + 1.0) * f * (f - 1.0) / 6.0 * d
}

fn cum_at(h: &[f64], cum: &[f64], x: f64) -> f64 {
    let k = x.floor() as usize;
    let f = x - k as f64;
    cum[k] + f * (h[k] + 0.5 * f * (h[k + 1] - h[k]))
}

// The loops index several arrays by one variable, as the Python reference does.
#[allow(clippy::needless_range_loop)]
pub fn run(m: &FluteModel, inp: &FluteInputs) -> FluteOut {
    let n = inp.pm.len();
    let (nn, nh, nk) = (m.nn, m.nh, m.nk);
    let dt = m.dt;
    let fs = m.fs;
    let mut p = vec![0.0; nn];
    let mut q = vec![0.0; nn - 1];
    let mut mm = vec![0.0; nk * (nn - 1)];
    let mut dq = vec![0.0; nk * (nn - 1)];
    let mut u = vec![0.0; nh];
    let mut phi_o = vec![0.0; nh];
    let mut mh = vec![0.0; nk * nh];
    let mut inj = vec![0.0; nn];
    let ne = m.re_k.len();
    let mut me = vec![0.0; ne];
    let mut u_foot = 0.0f64;
    let mut ue = 0.0f64;
    let mut phi_w = 0.0f64;
    let mut uj = 0.0f64;
    let mut v_hist = vec![0.0; n + 4];
    let mut v_cum = vec![0.0; n + 4];
    let mut xi_hist = vec![0.0; n + 4];
    let mut xi = 0.0f64;
    let mut g_prev = 0.0f64;
    let mut x_conv = vec![0.0; n + 1];
    let mut x_front = 0.0f64;
    let mut i_born = 0.0f64;
    let mut stopped = true;
    let mut out = FluteOut {
        emb: vec![0.0; n],
        holes: vec![0.0; n * nh],
        foot: vec![0.0; n],
        win: vec![0.0; n],
        v: vec![0.0; n],
        eta: vec![0.0; n],
        uj: vec![0.0; n],
        front: vec![0.0; n],
    };
    let drive = !inp.drive.is_empty();
    let rho_j = m.rho_j;
    let lc = m.lip_channel_m;
    let aq = 0.5 * dt / lc;
    for i in 0..n {
        // The jet's speed (the lips' channel's inertia, implicit).
        let pm = inp.pm[i].max(0.0);
        uj = (-1.0 + (1.0 + 4.0 * aq * (uj + dt * pm / (rho_j * lc))).sqrt()) / (2.0 * aq);
        if m.channel_stop {
            uj = uj.min((2.0 * pm / rho_j).sqrt());
        }
        let wj = inp.wj[i];
        let hj = inp.hj[i];
        let bj = m.b_over_h * hj * m.jet_spread;
        let wa = (wj - m.dead_m).max(0.5e-3);
        let mut dp_src = 0.0;
        let mut g_now = 0.0;
        x_conv[i + 1] = x_conv[i] + m.gamma * uj * dt;
        if uj > 0.05 && stopped {
            i_born = i as f64;
            stopped = false;
        }
        let mut tau_launch = f64::INFINITY;
        if m.launch {
            let target = x_conv[i + 1] - wa;
            // np.searchsorted(x_conv[: i + 2], target) (side left) - 1
            let k = x_conv[..i + 2].partition_point(|&v| v < target) as isize - 1;
            if target <= 0.0 || k < 0 {
                tau_launch = f64::INFINITY;
            } else {
                let k = k as usize;
                let frac = (target - x_conv[k]) / (x_conv[k + 1] - x_conv[k]).max(1e-30);
                tau_launch = (((i + 1) as f64) - (k as f64 + frac)) * dt;
            }
            if m.front && i_born > 0.0 && (((i + 1) as f64) - i_born) * dt < tau_launch {
                tau_launch = (((i + 1) as f64) - i_born) * dt;
            }
        }
        if uj > 0.05 {
            let tau = (if m.launch {
                tau_launch
            } else {
                wa / (m.gamma * uj)
            }) * (1.0 + inp.nzt[i]);
            let pos = ((i + 2) as f64) - tau * fs - 0.5;
            let mut eta;
            if m.fletcher {
                let xi_del = if pos >= 1.0 {
                    lagrange4(&xi_hist, pos)
                } else {
                    0.0
                };
                eta = xi_hist[i + 1] - (m.alpha_i_h / hj * wa).cosh() * xi_del;
            } else {
                let gain = hj / uj * (m.alpha_i_h / hj * wa).exp();
                let v_del;
                if m.edge_average > 0.0 && pos >= 1.0 {
                    let span = m.edge_average * 4.0 / std::f64::consts::PI * (2.0 * hj * wj).sqrt();
                    let half = (0.5 * span / (m.gamma * uj) * fs)
                        .min(pos - 1.0)
                        .min(((i + 1) as f64) - pos);
                    if half > 1e-3 {
                        v_del = (cum_at(&v_hist, &v_cum, pos + half)
                            - cum_at(&v_hist, &v_cum, pos - half))
                            / (2.0 * half);
                    } else {
                        v_del = lagrange4(&v_hist, pos);
                    }
                } else {
                    v_del = if pos >= 1.0 {
                        lagrange4(&v_hist, pos)
                    } else {
                        0.0
                    };
                }
                eta = gain * v_del;
            }
            eta += bj * inp.turb[i] * inp.nz[i];
            if m.eta_sat > 0.0 {
                let s_sat = m.eta_sat * bj;
                eta = s_sat * (eta / s_sat).tanh();
            }
            let arg = (eta - inp.y0[i]) / bj;
            g_now = bj * uj * arg.tanh();
            if m.jet_noise_pulsed {
                g_now += m.jet_noise * bj * uj * inp.nf[i] / arg.cosh().powi(2);
            } else {
                g_now += m.jet_noise * bj * uj * inp.nf[i];
            }
            if m.front {
                x_front += m.front_speed * uj * dt;
                let mut r = ((x_front - wj) / (m.front_head_h * hj)).clamp(0.0, 1.0);
                r = r * r * (3.0 - 2.0 * r);
                out.front[i] = r;
                g_now = if m.front_mean {
                    r * (g_now - bj * uj)
                } else {
                    r * g_now
                };
            }
            let delta_d = m.delta_d_scale * 4.0 / std::f64::consts::PI * (2.0 * hj * wj).sqrt();
            dp_src = m.jet_sign * rho_j * delta_d / wj * (g_now - g_prev) / dt * inp.jd[i];
            out.eta[i] = eta;
        } else {
            x_front = 0.0;
            stopped = true;
        }
        g_prev = g_now;
        if drive {
            dp_src = inp.drive[i];
        }
        out.uj[i] = uj;
        // Flows from the pressures at step i: the cells.
        let nc = nn - 1;
        for k in 0..nk {
            let row = k * nc;
            for c in 0..nc {
                let d = q[c] - mm[row + c];
                dq[row + c] = d;
                mm[row + c] += m.km[k] * d;
            }
        }
        for c in 0..nc {
            let mut qc = q[c] * m.c0[c];
            qc -= m.c1[c] * (p[c + 1] - p[c]);
            // (c2 * dq).sum(axis=0): the rows in order.
            let mut s = m.c2[c] * dq[c];
            for k in 1..nk {
                s += m.c2[k * nc + c] * dq[k * nc + c];
            }
            q[c] = qc - s;
        }
        // The holes.
        let row = inp.hole_row[i] as usize * nh;
        for h in 0..nh {
            let j = m.hole_j[h];
            let ph = m.hole_w0[h] * p[j] + m.hole_w1[h] * p[j + 1];
            let lo = inp.l_out[row + h];
            let gr = inp.g_rad[row + h];
            let mut s = m.rk_h[h] * mh[h];
            for k in 1..nk {
                s += m.rk_h[k * nh + h] * mh[k * nh + h];
            }
            let num = m.l_in[h] * u[h] / dt + ph + gr * phi_o[h] / lo + s;
            let den = m.l_in[h] / dt
                + inp.k_hole[row + h] * u[h].abs()
                + gr
                + m.r_visc[h]
                + inp.r_gap[row + h];
            u[h] = num / den;
            for k in 0..nk {
                mh[k * nh + h] += m.km[k] * (u[h] - mh[k * nh + h]);
            }
            phi_o[h] += dt * gr * (u[h] - phi_o[h] / lo);
        }
        // The window.
        let rw = inp.rw[i];
        let sw = std::f64::consts::PI * rw * rw;
        let r_top = m.riser_r_out.min(rw);
        let cone = m.riser_len / (std::f64::consts::PI * m.riser_r_in * r_top);
        let l_e = rho_j * (cone + m.riser_inner);
        let l_wr = inp.face[i] * rho_j * 0.8216 * rw / (std::f64::consts::PI * rw * rw);
        let gw = 1.0 / (sw / (rho_j * m.emb_c) + dt / l_wr);
        let a_vc = if ue < 0.0 {
            m.alpha_vc * m.alpha_vc_ratio
        } else {
            m.alpha_vc
        };
        let k_los = rho_j / (2.0 * (a_vc * sw).powi(2));
        let pe = m.emb_w0 * p[m.emb_j] + m.emb_w1 * p[m.emb_j + 1];
        let zc = rho_j * m.emb_c / sw;
        let mut rk_me = 0.0;
        let mut rk_sum = 0.0;
        for j in 0..ne {
            let rk = m.re_k[j] * zc;
            rk_me += rk * me[j];
            rk_sum += rk;
        }
        ue = (l_e * ue / dt + pe - dp_src + gw * phi_w / l_wr + rk_me)
            / (l_e / dt + k_los * ue.abs() + gw + rk_sum);
        for j in 0..ne {
            me[j] += m.km_e[j] * (ue - me[j]);
        }
        phi_w += dt * gw * (ue - phi_w / l_wr);
        v_hist[i + 2] = ue / sw;
        v_cum[i + 2] = v_cum[i + 1] + 0.5 * (v_hist[i + 1] + v_hist[i + 2]);
        xi = m.k_xi * xi + dt * ue / sw;
        xi_hist[i + 2] = xi;
        out.v[i] = ue / sw;
        // Pressures to step i + 1.
        for c in 1..nn - 1 {
            p[c] -= m.kp[c] * (q[c] - q[c - 1]);
        }
        p[0] -= m.kp[0] * q[0];
        inj.iter_mut().for_each(|v| *v = 0.0);
        for h in 0..nh {
            let j = m.hole_j[h];
            inj[j] += m.hole_inj0[h] * u[h];
            inj[j + 1] += m.hole_inj1[h] * u[h];
        }
        for c in 0..nn {
            p[c] -= inj[c];
        }
        p[m.emb_j] -= m.emb_inj0 * ue;
        p[m.emb_j + 1] -= m.emb_inj1 * ue;
        let pn0 = p[nn - 1];
        let pn1 = (pn0 + m.kpn * (q[nn - 2] - u_foot - m.beta * pn0 / 2.0)) / m.den_n;
        let u_foot_new = u_foot + m.beta * (pn0 + pn1);
        out.foot[i] = 0.5 * (u_foot + u_foot_new) + pn1 / m.r_foot;
        u_foot = u_foot_new;
        p[nn - 1] = pn1;
        out.holes[i * nh..(i + 1) * nh].copy_from_slice(&u);
        out.emb[i] = ue;
        out.win[i] = pe;
    }
    out
}
