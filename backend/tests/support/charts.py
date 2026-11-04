"""Valid synthetic chart configurations shared by API and browser acceptance."""
def spec(kind):
    config={'kind':kind,'x':'category','y':'value'}
    if kind in {'scatter','bubble','density2d','geo'}:config.update(x='longitude',y='latitude')
    if kind in {'stacked','grouped','percent_stacked','stacked_area','multi_line','matrix_heatmap','sankey'}:config['group']='region'
    if kind in {'heatmap','parallel','scatter_matrix'}:config['dimensions']=['value','other']
    if kind=='sunburst':config['dimensions']=['category','region']
    if kind=='calendar':config.update(x='time',time_unit='day')
    if kind=='combo':config['secondary_y']='other'
    if kind=='interval':config.update(lower='low',upper='high')
    if kind=='bullet':config['target']='other'
    return config
