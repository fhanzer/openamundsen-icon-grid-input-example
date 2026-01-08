import numpy as np
from rasterio.warp import Resampling

import openamundsen as oa

from utils import GridResampler, load_icon_ds, rel_hum_from_dew_point


def insert_meteo(model: oa.OpenAmundsen):
    icon_ds_cur = icon_ds.sel(time=model.date)

    temp = gr.resample(
        icon_ds_cur["T_2M"].values,
        method=Resampling.bilinear,
        trend_method=TEMP_TREND_METHOD,
        lapse_rate=FIXED_TEMP_LAPSE_RATE,  # only used for trend_method="fixed"
    )

    # Calculate RH via Td
    td_icon = oa.meteo.dew_point_temperature(
        icon_ds_cur["T_2M"].values,
        icon_ds_cur["RELHUM_2M"].values,
    )
    td = gr.resample(
        td_icon,
        method=Resampling.bilinear,
        trend_method=TEMP_TREND_METHOD,
        lapse_rate=FIXED_TEMP_LAPSE_RATE,  # only used for trend_method="fixed"
    )
    rel_hum = rel_hum_from_dew_point(temp, td)

    precip = gr.resample(icon_ds_cur["precip"].values, method=Resampling.bilinear)
    wind_u = gr.resample(icon_ds_cur["U_10M"].values, method=Resampling.bilinear)
    wind_v = gr.resample(icon_ds_cur["V_10M"].values, method=Resampling.bilinear)
    wind_speed = np.hypot(wind_u, wind_v)
    cloud_fraction = gr.resample(icon_ds_cur["CLCT"].values, method=Resampling.bilinear) / 100.0
    cloud_factor = oa.meteo.cloud_factor_from_cloud_fraction(cloud_fraction)

    model.state.meteo.temp[:] = temp
    model.state.meteo.precip[:] = precip
    model.state.meteo.wind_speed[:] = wind_speed
    model.state.meteo.rel_hum[:] = rel_hum
    model.state.meteo.cloud_fraction[:] = cloud_fraction
    model.state.meteo.cloud_factor[:] = cloud_factor


forecast_file = "icon-eu_2025-12-22T0000.nc"

# TEMP_TREND_METHOD = "fixed"
# TEMP_TREND_METHOD = "local_regression"
TEMP_TREND_METHOD = "global_regression"
FIXED_TEMP_LAPSE_RATE = -0.0047  # only used for method "fixed"

icon_ds = load_icon_ds(forecast_file)
icon_ds = icon_ds.rio.write_crs("epsg:4326")

config = oa.read_config("rofental.yml")
config.start_date = icon_ds.indexes["time"][0]
config.end_date = icon_ds.indexes["time"][-1]
config.simulation_timezone = 0

model = oa.OpenAmundsen(config)
model.initialize(meteo_callback=insert_meteo)

gr = GridResampler(
    icon_ds["HSURF"].values,
    icon_ds.rio.transform(),
    icon_ds.rio.crs,
    model.state.base.dem,
    model.grid.transform,
    model.grid.crs,
    (model.grid.xs.min(), model.grid.xs.max()),
    (model.grid.ys.min(), model.grid.ys.max()),
)

model.run()
model.gridded_output.data.to_netcdf("output_grids.nc")
