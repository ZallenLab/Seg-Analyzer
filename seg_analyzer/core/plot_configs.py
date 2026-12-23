# plot configurations

#plot types
plot_types = ['binned bar', 'correlation', 'distribution', 'time series']
distribution_plot_types = ['histogram', 'box', 'violin', 'polar']

# aggregate functions
all_aggregate_functions = [
	'mean', 
	'median', 
	'mode',
	'max', 
	'min', 
	'variance', 
	'standard deviation',
	'standard error',
	'sum',
	'coefficient of variation',
	'count'
]


# plot configs dictionary
plot_configs = {

	'aggregate':{
		'value': True,
		'description': 'If true, then aggregates metrics in each timepoint.',
		'type': 'boolean',
		'plot types': ['time series']
	},

	'aggregate function':{
		'value': 'mean',
		'description': 'Aggregate function used to combine measurements (e.g., mean, median).',
		'type': 'enum string',
		'enum values': all_aggregate_functions,
		'plot types': ['binned bar', 'time series'],
	},

	'alignment - exclude divisions':{
		'value': False,
		'description': 'When aligning a per timepoint time-series, excludes cells that appear/disappear as a result of a division.',
		'type': 'boolean',
		'plot types': ['time series'],
	},

	'alpha':{
		'value': 1,
		'description': 'Transparency of displayed colors (0.0 = fully transparent, 1.0 = fully opaque).',
		'type': 'float',
		'plot types': ['distribution', 'binned bar'],
		'min': 0.0,
		'max': 1.0,
		'distribution plot types': distribution_plot_types
	},

	'binned bar plot bin max':{
		'value': 90,
		'description': 'Maximum value for the rightmost bin in a binned bar plot.',
		'type': 'float',
		'plot types': ['binned bar'],
	},

	'binned bar plot bin min':{
		'value': 0,
		'description': 'Minimum value for the leftmost bin in a binned bar plot.',
		'type': 'float',
		'plot types': ['binned bar'],
	},

	'binned bar plot num bins':{
		'value': 10,
		'description': 'Number of bins for the bar plot.',
		'type': 'int',
		'plot types': ['binned bar'],
		'min':1
	},

	'box plot display outliers':{
		'value': True,
		'description': 'If true, displays outliers on box plots.',
		'type': 'boolean',
		'plot types': ['distribution'],
		'distribution plot types': ['box']
	},

	'box plot notch':{
		'value': False,
		'description': 'If true, displays a notched box plot.',
		'type': 'boolean',
		'plot types': ['distribution'],
		'distribution plot types': ['box']
	},


	'box plot orientation':{
		'value': 'vertical',
		'description': 'Orientation of the box and violin plots: horizontal or vertical.',
		'type': 'enum string',
		'plot types': ['distribution'],
		'enum values': ['horizontal', 'vertical'],
		'distribution plot types': ['box', 'violin']
	},


	'display correlation':{
		'value': 'none',
		'description': 'Display correlation value (none, correlation coefficient, coefficient of determination).',
		'type': 'enum string',
		'enum values': ['none', 'correlation coefficient', 'coefficient of determination'],
		'plot types': ['correlation'],
	},

	'error bars':{
		'value': 'none',
		'description': 'Error bars to display (none, standard deviation, standard error).',
		'type': 'enum string',
		'plot types': ['time series', 'binned bar'],
		'enum values': ['none', 'standard deviation', 'standard error'],
	},

	'fill':{
		'value': True,
		'description': 'If true, fills histogram bars, binned bars, box plots and violin plots with color.',
		'type': 'boolean',
		'plot types': ['distribution', 'binned bar'],
		'distribution plot types': ['histogram', 'box', 'violin']
	},

	'histogram bins - bin range type':{
		'value': 'default',
		'description': 'If default, then uses the default bins. If custom, then uses the histogram bins - min and histogram bins - max to determine the bins.',
		'type': 'enum string',
		'plot types': ['distribution'],
		'distribution plot types': ['histogram'],
		'enum values': ['default', 'custom'],
	},

	'histogram bins - max':{
		'value': 100,
		'description': 'Maximum value of histogram bin.',
		'type': 'float',
		'plot types': ['distribution'],
		'distribution plot types': ['histogram']
	},

	'histogram bins - min':{
		'value': 0,
		'description': 'Minimum value of histogram bin.',
		'type': 'float',
		'plot types': ['distribution'],
		'distribution plot types': ['histogram']
	},

	'histogram bins - count':{
		'value': 10,
		'description': 'Number of bins for histograms.',
		'type': 'int',
		'plot types': ['distribution'],
		'min': 1,
		'distribution plot types': ['histogram','polar']
	},


	'legend':{
		'value': True,
		'description': 'If true, displays the legend.',
		'type': 'boolean',
		'plot types': plot_types,
		'distribution plot types': distribution_plot_types
	},

	'marker - correlation':{
		'value': 'o',
		'description': "Type of marker for correlation plot ('o', 'x').",
		'type': 'enum string',
		'plot types': ['correlation'],
		'enum values': ['o', 'x'],
	},

	'marker - time series':{
		'value': 'o',
		'description': "Type of marker for time series plot (none, 'o', 'x').",
		'type': 'enum string',
		'plot types': ['time series'],
		'enum values': ['none', 'o', 'x'],
	},

	'normalize by first timepoint':{
		'value': False,
		'description': 'Divide each metric value by the value at the first timepoint in the series.',
		'type': 'boolean',
		'plot types': ['time series'],
	},

	'normalize by first timepoint - exclude if no data in first timepoint':{
		'value': False,
		'description': 'If true, excludes data that has no valid value in the first timepoint',
		'type': 'boolean',
		'plot types': ['time series'],
	},

	'normalize histogram':{
		'value':  False,
		'description': 'If true, normalizes the histogram to display percentages, otherwise displays frequencies.',
		'type': 'boolean',
		'plot types': ['distribution'],
		'distribution plot types': ['histogram','polar']
	},



	'polar plot angle range':{
		'value': '0 to 90',
		'description': 'Angle range for polar plots (e.g., 0 to 90, -90 to 90, 0 to 180).',
		'type': 'enum string',
		'plot types': ['distribution'],
		'enum values': ['0 to 90', '-90 to 90', '0 to 180'],
		'distribution plot types': ['polar']
	},


	'polar plot angle units':{
		'value': 'degrees',
		'description': 'Units for angles in polar plots (degrees or radians).',
		'type': 'enum string',
		'plot types': ['distribution'],
		'enum values': ['degrees', 'radians'],
		'distribution plot types': ['polar']
	},

	'pool across datasets':{
		'value': False,
		'description': 'If true, pools together collections with the same name across datasets.',
		'type': 'boolean',
		'plot types': ['distribution', 'correlation', 'binned bar'],
		'distribution plot types': distribution_plot_types
	},


	'stack histogram':{
		'value': False,
		'description': 'If true, stacks histogram bars for multiple datasets or collections.',
		'type': 'boolean',
		'plot types': ['distribution'],
		'distribution plot types': ['histogram']
	},

	
}


 


