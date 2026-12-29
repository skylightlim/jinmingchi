/* cloth_step.c: the inner loop of Cloth in sew.py, the same arithmetic in C (about 40 times faster). sew.py compiles it by itself: cc -O3 -march=native -shared -fPIC */
#include <math.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
typedef double D; typedef int64_t I;
void run(I steps, I n, D *x, D *v, const D *m, D dt, D grav, D air, D mu, const D *wind,
         I nh, const I *H, const D *K, I ne, const I *E, const D *L, const D *wa, const D *wb, const D *deg,
         I np, const I *P, const D *nj, const D *side, D thick,
         I nc, const I *ci, D *co, const D *cn, const D *cv, const D *cl, const I *cg, I ng,
         I gg, const I *gi, const D *gs, D half,
         I nt, const I *T, const D *G, const D *A, const D *Sh, const D *lam)
{
    D *f = malloc(3 * n * sizeof(D)), *p = malloc(3 * n * sizeof(D)), *q = malloc(3 * n * sizeof(D)); I *cnt = malloc(n * sizeof(I));
    for (I s = 0; s < steps; s++) {
        memset(f, 0, 3 * n * sizeof(D));
        for (I h = 0; h < nh; h++) for (int k = 0; k < 3; k++) {
            const I *a = H + 4 * h; const D *w = K + 4 * h; D g = w[0] * x[3 * a[0] + k] + w[1] * x[3 * a[1] + k] + w[2] * x[3 * a[2] + k] + w[3] * x[3 * a[3] + k];
            for (int j = 0; j < 4; j++) f[3 * a[j] + k] -= w[j] * g;
        }
        for (I t = 0; t < nt; t++) {                                  /* shear: warp and weft turn against each other, a soft spring */
            const I *a = T + 3 * t; const D *g = G + 6 * t; D u[3], w[3], s2 = 0; for (int k = 0; k < 3; k++) { u[k] = w[k] = 0; for (int j = 0; j < 3; j++) { u[k] += g[2 * j] * x[3 * a[j] + k]; w[k] += g[2 * j + 1] * x[3 * a[j] + k]; } s2 += u[k] * w[k]; }
            D c = -Sh[t] * A[t] * s2; for (int j = 0; j < 3; j++) for (int k = 0; k < 3; k++) f[3 * a[j] + k] += c * (g[2 * j] * w[k] + g[2 * j + 1] * u[k]);
        }
        D damp = fmax(0, 1 - air * dt);
        for (I i = 0; i < n; i++) {
            D *u = v + 3 * i; for (int k = 0; k < 3; k++) u[k] += dt * f[3 * i + k] / m[i];
            u[2] -= dt * grav; if (wind) for (int k = 0; k < 3; k++) u[k] += dt * wind[3 * i + k];
            D sp = 0; for (int k = 0; k < 3; k++) { u[k] *= damp; sp += u[k] * u[k]; } sp = sqrt(sp);
            D c = fmin(1, 3 / fmax(sp, 1e-9)); for (int k = 0; k < 3; k++) { u[k] *= c; p[3 * i + k] = x[3 * i + k] + dt * u[k]; }
        }
        memset(q, 0, 3 * n * sizeof(D));
        for (I e = 0; e < ne; e++) {
            I a = E[2 * e], b = E[2 * e + 1]; D d[3], l = 0; for (int k = 0; k < 3; k++) { d[k] = p[3 * b + k] - p[3 * a + k]; l += d[k] * d[k]; } l = sqrt(l); D r = (l - L[e]) / fmax(l, 1e-9);
            for (int k = 0; k < 3; k++) { q[3 * a + k] += d[k] * r * wa[e]; q[3 * b + k] -= d[k] * r * wb[e]; }
        }
        for (I t = 0; t < nt; t++) for (int d = 0; d < 2; d++) {      /* stretch: the threads keep their length, along the warp and along the weft */
            const I *a = T + 3 * t; const D *g = G + 6 * t; D u[3], l = 0; for (int k = 0; k < 3; k++) { u[k] = 0; for (int j = 0; j < 3; j++) u[k] += g[2 * j + d] * p[3 * a[j] + k]; l += u[k] * u[k]; } l = sqrt(l); D r = (l - 1) / fmax(l, 1e-9) * lam[2 * t + d];
            for (int j = 0; j < 3; j++) for (int k = 0; k < 3; k++) q[3 * a[j] + k] -= r * g[2 * j + d] / m[a[j]] * u[k];
        }
        for (I i = 0; i < n; i++) for (int k = 0; k < 3; k++) p[3 * i + k] += q[3 * i + k] / deg[i];
        if (np) {
            memset(q, 0, 3 * n * sizeof(D)); memset(cnt, 0, n * sizeof(I));
            for (I e = 0; e < np; e++) {
                I a = P[2 * e], b = P[2 * e + 1]; D g = 0; for (int k = 0; k < 3; k++) g += (p[3 * a + k] - p[3 * b + k]) * nj[3 * e + k]; g *= side[e];
                D c = fmin(fmax(thick - g, 0), thick) * .12; if (c > 0) { cnt[a]++; cnt[b]++; for (int k = 0; k < 3; k++) { D w = nj[3 * e + k] * side[e] * c; q[3 * a + k] += w; q[3 * b + k] -= w; } }
            }
            for (I i = 0; i < n; i++) if (cnt[i]) { D w = sqrt((D)cnt[i]); for (int k = 0; k < 3; k++) p[3 * i + k] += q[3 * i + k] / w; }
        }
        for (I c = 0; c < nc; c++) {                                   /* skin and inner layers, one shell after the other */
            I i = ci[c]; D *o = co + 3 * c, pen = 0; const D *nr = cn + 3 * c, *w = cv + 3 * c; for (int k = 0; k < 3; k++) { o[k] += w[k] * dt; pen += (p[3 * i + k] - o[k]) * nr[k]; } pen = cl[c] - pen; if (pen <= 0) continue;
            D t[3], tn = 0, tl = 0; for (int k = 0; k < 3; k++) { p[3 * i + k] += nr[k] * pen; t[k] = p[3 * i + k] - x[3 * i + k] - w[k] * dt; tn += t[k] * nr[k]; } for (int k = 0; k < 3; k++) { t[k] -= nr[k] * tn; tl += t[k] * t[k]; } tl = sqrt(tl);
            D r = fmin(1, mu * (pen + 2e-6) / fmax(tl, 1e-9)); for (int k = 0; k < 3; k++) p[3 * i + k] -= t[k] * r;
        }
        for (I g = 0; g < gg; g++) { I i = gi[g]; p[3 * i] = gs[g] * fmax(p[3 * i] * gs[g], half); }
        for (I i = 0; i < 3 * n; i++) { v[i] = (p[i] - x[i]) / dt; x[i] = p[i]; }
    }
    free(f); free(p); free(q); free(cnt);
}
