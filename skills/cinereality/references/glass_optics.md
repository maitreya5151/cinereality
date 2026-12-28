# Soda-Lime & Specialty Glass Optical Constants

## Rubin (1985) Dispersion Formula (360-830 nm)
For standard soda-lime-silica domestic glassware:
- $n(\lambda) = 1.5130 - 0.003169\,\lambda^2 + 0.003962\,\lambda^{-2}$ (wavelength $\lambda$ in $\mu\text{m}$)
- Violet (400 nm): $n = 1.53726$, TIR critical angle $= 40.58^\circ$, normal Fresnel $R_0 = 4.48\%$
- Sodium d-line (587.56 nm): $n = 1.52338$, TIR critical angle $= 41.03^\circ$, Brewster $= 56.72^\circ$, $R_0 = 4.30\%$
- Deep Red (700 nm): $n = 1.51953$, TIR critical angle $= 41.15^\circ$, $R_0 = 4.25\%$
- Abbe Number $V_d = 63.97$; 60-degree prism spread (430 nm to 680 nm) $\approx 1.21^\circ$.

## Beer-Lambert Bulk Iron Absorption ($\text{Fe}^{2+}$)
$$T(\lambda, l) = \exp(-\alpha(\lambda) l)$$
- Typical clear domestic soda-lime absorption at 587.6 nm: $0.08335\text{ cm}^{-1}$ (green-tinted up to $0.42210\text{ cm}^{-1}$).
- Practical RGB absorption coefficients ($\text{m}^{-1}$): Red $9.0$, Green $1.5$, Blue $4.0$.
- Through a 2.8 mm wall: Green/Red ratio $= 1.02\times$ (appears clear).
- Along a 45 mm fractured TIR edge: Red $66.7\%$, Green $93.5\%$ $\rightarrow$ **1.40x emerald green edge glow**.

## Surface Micro-Imperfections & Fracture Zones (OpenPBR 1.1 / Custom BSDF)
- Exterior tumbler wall: roughness `0.002-0.015` (micro dishwashing scratches) + optional thin-film oil smudge (`thin_film_thickness: 0.25-0.45 um`).
- Fresh interior fracture faces (tagged by distance from impact origin):
  - **Mirror zone** ($< 8\text{ mm}$): roughness `0.001` (specular cleavage).
  - **Mist zone** ($8\text{--}22\text{ mm}$): roughness `0.040`.
  - **Hackle zone** ($> 22\text{ mm}$): roughness `0.140` (micro-striated ridges).
