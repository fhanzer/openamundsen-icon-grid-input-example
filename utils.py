from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import rasterio.warp
import rasterio.windows
import xarray as xr

import openamundsen as oa


class GridResampler:
    def __init__(
        self,
        src_dem,
        src_transform,
        src_crs,
        dst_dem,
        dst_transform,
        dst_crs,
        x_bounds,
        y_bounds,
        num_pad=1,  # number of rows/columns to pad on each side (i.e. include also "stations" outside of the grid extent)
        num_lapse_rate_pad=1,  # number of rows/columns to pad when calculating the lapse rate (e.g. 1 = use 3x3 window)
    ):
        ll_xy_src = (min(x_bounds), min(y_bounds))
        ur_xy_src = (max(x_bounds), max(y_bounds))
        xs_dst, ys_dst = oa.util.transform_coords(
            (ll_xy_src[0], ur_xy_src[0]),
            (ll_xy_src[1], ur_xy_src[1]),
            dst_crs,
            src_crs,
        )

        ll_rowcol = rasterio.transform.rowcol(src_transform, xs_dst[0], ys_dst[0])
        ur_rowcol = rasterio.transform.rowcol(src_transform, xs_dst[1], ys_dst[1])

        min_row = min(ll_rowcol[0], ur_rowcol[0]) - num_pad
        max_row = max(ll_rowcol[0], ur_rowcol[0]) + num_pad
        min_col = min(ll_rowcol[1], ur_rowcol[1]) - num_pad
        max_col = max(ll_rowcol[1], ur_rowcol[1]) + num_pad

        self.src_dem = src_dem
        self.src_transform = src_transform
        self.src_crs = src_crs
        self.dst_dem = dst_dem
        self.dst_transform = dst_transform
        self.dst_crs = dst_crs
        self.min_row = min_row
        self.max_row = max_row
        self.min_col = min_col
        self.max_col = max_col
        self.num_pad = num_pad
        self.num_lapse_rate_pad = num_lapse_rate_pad

    def resample(
        self,
        data,
        method=rasterio.warp.Resampling.bilinear,
        trend_method=None,
        lapse_rate=None,
    ):
        min_row = self.min_row
        max_row = self.max_row
        min_col = self.min_col
        max_col = self.max_col
        row_slice = slice(self.min_row, self.max_row + 1)
        col_slice = slice(self.min_col, self.max_col + 1)
        win = rasterio.windows.Window.from_slices(row_slice, col_slice)

        kwargs = dict(
            src_transform=rasterio.windows.transform(win, self.src_transform),
            src_crs=self.src_crs,
            dst_transform=self.dst_transform,
            dst_crs=self.dst_crs,
            dst_nodata=np.nan,
        )

        assert data.shape == self.src_dem.shape
        icon_dem_local = self.src_dem[row_slice, col_slice]
        icon_data_local = data[row_slice, col_slice]

        if trend_method is None:
            data_interp = np.zeros(self.dst_dem.shape)
            rasterio.warp.reproject(icon_data_local, data_interp, resampling=method, **kwargs)
            return data_interp
        elif trend_method == "local_regression":
            lapse_rate_local = np.zeros(icon_dem_local.shape)

            for row_num, row in enumerate(range(min_row, max_row + 1)):
                for col_num, col in enumerate(range(min_col, max_col + 1)):
                    local_row_slice = slice(
                        row - self.num_lapse_rate_pad,
                        row + self.num_lapse_rate_pad + 1,
                    )
                    local_col_slice = slice(
                        col - self.num_lapse_rate_pad,
                        col + self.num_lapse_rate_pad + 1,
                    )
                    data_local = data[local_row_slice, local_col_slice]
                    elevs_local = self.src_dem[local_row_slice, local_col_slice]
                    slope, intercept = np.polyfit(elevs_local.flat, data_local.flat, 1)
                    lapse_rate_local[row_num, col_num] = slope

            lapse_rate = np.zeros(self.dst_dem.shape)
            rasterio.warp.reproject(lapse_rate_local, lapse_rate, resampling=method, **kwargs)
        elif trend_method == "global_regression":
            lapse_rate = np.polyfit(
                icon_dem_local.flat,
                icon_data_local.flat,
                1,
            )[0]
        elif trend_method == "fixed":
            assert lapse_rate is not None

        if trend_method == "local_regression":
            residuals = icon_data_local - lapse_rate_local * icon_dem_local
        else:
            residuals = icon_data_local - lapse_rate * icon_dem_local

        residuals_interp = np.zeros(self.dst_dem.shape)
        rasterio.warp.reproject(residuals, residuals_interp, resampling=method, **kwargs)

        data_interp = residuals_interp + lapse_rate * self.dst_dem

        return data_interp


def rel_hum_from_dew_point(t, td):
    sat_vap_press_dew_point = oa.meteo.saturation_vapor_pressure(td, over="water")
    sat_vap_press_temp = oa.meteo.saturation_vapor_pressure(t, over="water")
    rel_hum = 100 * sat_vap_press_dew_point / sat_vap_press_temp
    return rel_hum.clip(min=0, max=100)


def load_icon_ds(forecast_file: str | Path):
    ds = xr.load_dataset(forecast_file)

    # Interpolate 3h -> 1h
    ds = ds.resample(time="1h").interpolate("linear")

    # Un-accumulate precipitation
    ds["precip"] = ds["TOT_PREC"].copy()
    vals = ds["precip"].values.copy()
    vals[1:, :, :] -= vals[:-1, :, :].copy()
    ds["precip"][:] = vals.clip(min=0)

    return ds
