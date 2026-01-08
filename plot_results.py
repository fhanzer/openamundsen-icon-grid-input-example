import matplotlib.pyplot as plt
import numpy as np
import rioxarray
import xarray as xr

from utils import load_icon_ds

forecast_file = "icon-eu_2025-12-22T0000.nc"
results_file = "output_grids.nc"
varnames = [
    ("T_2M", "temp"),
    ("precip", "precip"),
    ("RELHUM_2M", "rel_hum"),
    ("wind_speed", "wind_speed"),
    ("sw_in", "sw_in"),
]

nwp_ds = load_icon_ds(forecast_file)
oa_ds = xr.load_dataset(results_file)

nwp_ds["wind_speed"] = nwp_ds["U_10M"].copy() * np.nan
nwp_ds["wind_speed"].values = np.hypot(nwp_ds["U_10M"], nwp_ds["V_10M"])
nwp_ds["sw_in"] = nwp_ds["ASWDIR_S"] + nwp_ds["ASWDIFD_S"]

nwp_ds = nwp_ds[[v[0] for v in varnames]]
nwp_ds = nwp_ds.rio.write_crs("epsg:4326")
nwp_ds_reproj = nwp_ds.rio.reproject_match(oa_ds, resampling="nearest")

##

# date = nwp_ds.indexes["time"][0]
date = "2025-12-24 14:00"

nwp_ds_cur = nwp_ds_reproj.sel(time=date)
oa_ds_cur = oa_ds.sel(time=date)

plt.close("all")
fig, axarr = plt.subplots(
    nrows=2,
    ncols=len(varnames),
    squeeze=False,
    figsize=(15, 5),
    constrained_layout=True,
)

for var_num, (nwp_var, oa_var) in enumerate(varnames):
    all_vals = np.append(nwp_ds_cur[nwp_var].values.flat, oa_ds_cur[oa_var].values.flat)
    min_val, max_val = np.nanmin(all_vals), np.nanmax(all_vals)
    axarr[0, var_num].imshow(nwp_ds_cur[nwp_var], interpolation="none", vmin=min_val, vmax=max_val)
    axarr[1, var_num].imshow(oa_ds_cur[oa_var], interpolation="none", vmin=min_val, vmax=max_val)
    axarr[0, var_num].set_title(oa_var)

for ax in axarr.flat:
    ax.set_xticklabels([])
    ax.set_yticklabels([])

axarr[0, 0].set_ylabel("raw")
axarr[1, 0].set_ylabel("interpolated")

fig.suptitle(date)

plt.show()

##
