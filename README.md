# openAMUNDSEN ICON grid input example

Small example showing how to run openAMUNDSEN with gridded input data.

The file `icon-eu_2025-12-22T0000.nc` contains fields from an ICON-EU forecast run.
These are mapped to the openAMUNDSEN model grid as follows:

- Temperature is interpolated with an elevation dependency. The lapse rate can be derived from the grid data or supplied as a fixed value.
- The same is done for dew point temperature (used for deriving relative humidity).
- Precipitation, cloudiness (used for deriving global radiation) and wind speed are interpolated directly using bilinear interpolation.

## Requirements

- `matplotlib`
- `netCDF4`
- `numpy`
- `openamundsen`
- `pandas`
- `rasterio`
- `rioxarray`
- `xarray`

## Usage

1. Run the model:

```bash
python run_icon.py
```

This produces `output_grids.nc` in the current directory.

2. Plot results:

```bash
python plot_results.py
```

This creates this figure:

<img width="2250" height="750" alt="results" src="https://github.com/user-attachments/assets/99b28066-20a1-453c-8e56-1c466ded2079" />

