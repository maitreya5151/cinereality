# Hertzian Impact Mechanics, Griffith Fracture & Rayleigh Modal Damping

## Hertzian Contact Equations (Glass Rim vs Rigid Floor)
Effective elastic modulus:
$$E^* = \left(\frac{1-\nu_1^2}{E_1} + \frac{1-\nu_2^2}{E_2}\right)^{-1}$$
Maximum indentation $\delta_{\max}$, contact duration $\tau_c$, peak force $F_{\max}$, peak pressure $p_0$, and radial edge tensile stress $\sigma_{r,\text{max}}$:
- $\delta_{\max} = \left(\frac{15 m v^2}{16 E^* \sqrt{R_{\text{eff}}}}\right)^{2/5}$
- $\tau_c = 2.87 \left(\frac{m^2}{R_{\text{eff}} (E^*)^2 v}\right)^{1/5}$
- $F_{\max} = \frac{4}{3} E^* \sqrt{R_{\text{eff}}} \delta_{\max}^{3/2}$
- $\sigma_{r,\text{max}} = \frac{1 - 2\nu_1}{3} p_0$ (fracture initiates when $\sigma_{r,\text{max}} > \sigma_{\text{tensile}}$).

## Calibrated Material Constants

| Material | $\rho$ (kg/m3) | $E$ (GPa) | $\nu$ | $K_{Ic}$ (MPa$\cdot\sqrt{\text{m}}$) | Tensile Failure (MPa) | Rayleigh $\alpha$ | Rayleigh $\beta$ |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Annealed Soda-Lime Glass | 2500 | 70.0 | 0.22 | 0.75 | 55.0 | 1.0 | 1.0e-7 |
| Tempered Soda-Lime Glass | 2500 | 70.0 | 0.22 | 0.75 | 140.0 | 1.0 | 1.0e-7 |
| Borosilicate (BK7 / Pyrex) | 2230 | 64.0 | 0.20 | 0.77 | 70.0 | 1.0 | 0.9e-7 |
| Lead Crystal (24% PbO) | 3100 | 61.0 | 0.23 | 0.65 | 45.0 | 0.6 | 0.7e-7 |
| Slate Stone Tile (Substrate) | 2700 | 65.0 | 0.22 | - | - | 18.0 | 4.0e-7 |
| Oak Hardwood (Substrate) | 750 | 11.0 | 0.25 | - | - | 60.0 | 2.0e-6 |
| Concrete Slab (Substrate) | 2400 | 35.0 | 0.20 | - | - | 25.0 | 5.0e-7 |

## Modal Decay Law
$$d_i = \frac{\alpha + \beta \omega_i^2}{2}, \qquad T_{60,i} = \frac{6 \ln(10)}{d_i}$$
Intact tumbler bell tone (~1,150 Hz) rings ~4,442 ms; a 1.5 cm shard (8,800 Hz) decays in ~90 ms; a 6 mm splinter (15,500 Hz) decays in ~29 ms.
