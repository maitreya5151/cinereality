# Virtual Phantom Flex4K Optics, Shutter Ramp & ACES 2.0 Finishing

## Virtual Cinema Rig Preset (Default)
- **Camera**: Phantom Flex4K Super-35 (`27.6 mm x 15.5 mm`, `4096 x 2160` DCI 4K, pixel pitch `6.74 um`).
- **Lens**: `85 mm T2.0` cinema prime, focus distance `1.20 m`, horizontal FOV `18.45 deg`, aperture radius `21.25 mm`.
- **Dynamic Time Ramp**: `24 fps` (table tip & fall) -> `1000 fps` (impact window & shard cloud) -> `24 fps` (settle).
- **180-Degree Shutter Motion Blur** ($t_{\text{exp}} = 1 / (2 \cdot \text{fps})$):
  - At `24 fps`: 5 m/s shard smears `104.2 mm` (`~1,095 px`).
  - At `1000 fps`: 5 m/s shard smears `2.5 mm` (`~26.3 px`) — crisp spinning glass facets.

## Linear-Light Optical Finishing Sequence (Strictly Scene-Referred ACEScg Float)
1. **Spencer et al. (1995) Veiling Glare PSF**: Multi-scale wide-tail convolution on HDR highlights (`> 1.5`).
2. **3-Bounce Red-Dominant Film Halation**: Weights `4/7`, `2/7`, `1/7`, base $\sigma_0 = 65\,\mu\text{m}$ (`~9.65 px` at 4K Super-35).
3. **CMOS Physical Noise**: Fixed-pattern PRNU (`1.2%`), Poisson photon shot noise (`full_well = 42,000 e-`), Gaussian read noise (`3.2 e-`).
4. **ACES 2.0 Output Transform**: `PyOpenColorIO` using `studio-config-v4.0.0_aces-v2.0_ocio-v2.5.ocio` (Hellwig 2022 JMh + Daniele tonescale).
5. **Mastering**: FFmpeg ProRes 4444 XQ (`-c:v prores_ks -profile:v 5`) + 10-bit H.265 (`-crf 16 -pix_fmt yuv420p10le`).
