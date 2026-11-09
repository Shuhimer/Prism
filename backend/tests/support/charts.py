"""Valid synthetic chart configurations shared by API and browser acceptance."""
def spec(kind):
    config={'kind':kind,'x':'category','y':'value'}
    if kind in {'scatter','bubble','density2d','geo'}:config.update(x='longitude',y='latitude')
    if kind in {'stacked','grouped','percent_stacked','stacked_area','multi_line','matrix_heatmap','sankey'}:config['group']='region'
    if kind in {'heatmap','parallel','scatter_matrix'}:config['dimensions']=['value','other']
    if kind=='sunburst':config['dimensions']=['category','region']
    if kind=='calendar':config.update(x='time',time_unit='day')
    if kind=='mosaic':config.update(group='region',y='')
    if kind=='missingness':config.update(x='',y='',dimensions=['value','other'])
    if kind=='qq':config.update(x='',group='region')
    if kind=='network':config.update(x='category',group='region',y='')
    if kind=='gantt':config.update(x='time',y='time',group='category',resource='region',time_unit='raw')
    if kind in {'acf','pacf'}:config.update(x='time',time_unit='raw')
    if kind=='bump':config.update(x='time',group='region',time_unit='day')
    if kind=='bland_altman':config.update(x='value',y='other')
    if kind=='candlestick':config.update(x='time',secondary_y='value',lower='low',upper='high')
    if kind=='dumbbell':config.update(secondary_y='other',aggregation='mean')
    if kind=='combo':config['secondary_y']='other'
    if kind=='interval':config.update(lower='low',upper='high')
    if kind=='forest':config.update(lower='low',upper='high')
    if kind=='bullet':config['target']='other'
    return config
