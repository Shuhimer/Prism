"""Only root-selected, finalized contracts are registered for actual execution.

R01 proposals are an inventory, not behavior assertions or acceptance gates.
"""
from .charts import forest_checks,forest_numeric_checks
from .distributions import distribution_checks,parity_checks,density_checks,box_checks,percent_checks
from .analyses import welch_checks,positive_class_checks
from .discovery import discovery_checks
from .compact import compact_checks
from .affected import affected_checks,header_checks,kde_brush_checks,point_checks
from .reset_actions import reset_checks
from .density2d import density_checks as constant_density_checks,density_remaining,density_max_probe
from .numeric_x_matrix import numeric_x_checks,matrix_checks,matrix_native_rows_checks,r08_representative_checks
from .numeric_axes import axis_checks,histogram_checks,interval_clean_checks,waterfall_checks,waterfall_guard_checks
from .pca_label import pca_label_checks
from .density_offset import offset_checks,offset_builder_checks,offset_chip_checks


def charts(review,page,url,client):
    forest_checks(review,page,url,client)
    forest_numeric_checks(review,page,url,client)
    distribution_checks(review,page,url,client)


def analyses(review,page,url,client):
    welch_checks(review,page,url,client)
    positive_class_checks(review,page,url,client)
    parity_checks(review,page,url,client)


def remaining_affected(review,page,url,client):
    header_checks(review,page,url,client)
    kde_brush_checks(review,page,url,client)


def layout_checks(review,page,url,client):
    kde_brush_checks(review,page,url,client)
    box_checks(review,page,url,client)


SELECTED_CASES={'charts':charts,'analyses':analyses,'discovery':discovery_checks,'compact':compact_checks,
    'inference':welch_checks,'positive':positive_class_checks,'parity':parity_checks,'distributions':distribution_checks,
    'density':density_checks,'box':box_checks,'percent':percent_checks,'forest_numeric':forest_numeric_checks,
    'affected':affected_checks,'remaining_affected':remaining_affected,'native_points':point_checks,'kde_brush':kde_brush_checks,'layout':layout_checks,'reset':reset_checks,'density2d':constant_density_checks,'density_remaining':density_remaining,'density_max_probe':density_max_probe,'pca_label':pca_label_checks,'density_offset':offset_checks,'density_offset_builder':offset_builder_checks,'density_offset_chip':offset_chip_checks,'numeric_axes':axis_checks,'represented_histogram':histogram_checks,'interval_clean':interval_clean_checks,'waterfall_prefixes':waterfall_checks,'waterfall_guard':waterfall_guard_checks,'numeric_x':numeric_x_checks,'matrix_colors':matrix_checks,'matrix_native_rows':matrix_native_rows_checks,'r08_representative':r08_representative_checks}
