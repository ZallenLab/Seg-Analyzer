from .plot_configs import all_aggregate_functions


# descriptions of metric types
metric_type_descriptions = {
	'per timepoint': 'Per timepoint metrics are metrics where a measurement can be made on a structure for every timepoint.',
	'per lifetime': 'Per lifetime metrics are metrics where one measurement can be made for a global structure over its lifetime.',
}

# dictionary that specified which plot types
# are allowed for each metric type

metric_plot_types = {
	'per timepoint':['distribution', 'correlation', 'time series', 'binned bar'],
	'per lifetime':['distribution'],
	'cluster':['time series']
}

# dictionary that specifies all metrics
metrics = {

	# per timepoint metrics are metrics where measurements can be made
	# on every local structure, independent of structures in other timepoints

	'per timepoint':{

		'cell':{
			'alignment index':{
				'configs': ['aspect ratio weighting', 'aspect ratio weighting factor'],
				'units': None,
				'description': 'Measures the similarity between the orientation of a cell and the orientations of its neighbors. Calculated based on cell long axis angle or cell long axis angle weighted by the cell aspect ratio.\n\nFor a cell i with long axis angle θ_i and adjacent cells j ∈ N(i) with long axis angles θ_j, the alignment index is:\n                                              AIi = (1/|N(i)|) Σ_{j ∈ N(i)} cos(2(θj − θi))\n\nIf aspect ratio weighting is enabled, each term is weighted by the aspect ratio weight of the adjacent cell, and the result is further weighted by the aspect ratio weight of cell i:\n                           \n                            AIi = w(ARi) · (1/|N(i)|) Σ_{j ∈ N(i)} cos(2(θj − θi)) · w(ARj)\n\nwhere the aspect ratio weight is:\n                              \n                                 w(AR) = max(0, 1 − exp( ln(0.01)/(κ − 1) · (AR − 1) ))\n\nand κ is the aspect ratio weighting factor.'
			},
			'area':{
				'configs':['length units', 'segmentation type'],
				'units': 'length_squared',
				'description':'Area of the cell. Computed based on the number of pixels for the instance segmentation, or the area of the polygon for the node-edge segmentation.'
			},
			'aspect ratio':{
				'configs':['segmentation type'],
				'units':  'dimensionless ratio',
				'description': 'Ratio of the cell long axis length to the cell short axis length.'
			},
			'average neighbor number of neighbors':{
				'configs':['neighbors min adjacent pixels', 'segmentation type'],
				'units': 'count',
				'description': 'Average number of neighbors of the cell’s neighbors.'
			},
			'centroid x':{
				'configs':['length units', 'reference axis'],
				'units': 'length',
				'description': 'x-coordinate of the cell centroid. The centroid is computed as the mean position of all pixels in the cell’s instance segmentation.'
			},
			'centroid y':{
				'configs':['length units', 'reference axis'],
				'units': 'length',
				'description': 'y-coordinate of the cell centroid. The centroid is computed as the mean position of all pixels in the cell’s instance segmentation.'
			},

			'long axis angle':{
				'configs':['angle range', 'angle units', 'reference axis', 'segmentation type'],
				'units': 'angle',
				'description':'Angle of the major axis of an ellipse fit to the cell boundary, relative to the reference axis.'
			},
			'long axis length':{
				'configs':['length units', 'segmentation type'],
				'units': 'length',
				'description':'Length of the major axis of an ellipse fit to the cell boundary.'
			},
			'number of edges':{
				'configs':[],
				'units': 'count',
				'description': 'Number of edges of the cell. Computed on the node-edge segmentation.',
				'discrete': True
			},
			'number of neighbors':{
				'configs':['neighbors min adjacent pixels', 'segmentation type'],
				'units': 'count',
				'description': 'Number of neighboring cells. For the instance segmentation, the number of cells that contact the cell by at least neighbors min adjacent pixels number of pixels. For the node-edge segmentation, the number of cells that share an edge with the cell.',
				'discrete': True
			},
	
			'perimeter':{
				'configs':['length units', 'segmentation type'],
				'units': 'length',
				'description': 'Perimeter of the cell. Computed as the arc length of the contour defined by the border pixels for the instance segmentation, or as the sum of all edge lengths for the node-edge segmentation.'
			},
			'shape index':{
				'configs':['segmentation type'],
				'units':  'dimensionless ratio',
				'description': 'Ratio of the cell perimeter to the square root of the cell area.'
			},
			'short axis angle':{
				'configs':['angle range', 'angle units', 'reference axis', 'segmentation type'],
				'units': 'angle',
				'description': 'Angle of the minor axis of an ellipse fit to the cell boundary, relative to the reference axis.'
			},
			'short axis length':{
				'configs':['length units', 'segmentation type'],
				'units': 'length',
				'description': 'Length of the minor axis of an ellipse fit to the cell boundary.'
			},
			'span':{
				'configs':['length units',  'reference axis', 'segmentation type'],
				'units': 'length',
				'description': 'Length of the cell’s extent along the reference axis.'
			},
			'span ratio':{
				'configs':['reference axis', 'segmentation type'],
				'units':  'dimensionless ratio',
				'description': 'Ratio of the cell span parallel to the reference axis to the cell span perpendicular to the reference axis.'
			},

		},

		'edge':{
			'angle':{
				'configs':['angle range', 'angle units', 'reference axis'],
				'units': 'angle',
				'description': 'Angle of the edge relative to the reference axis.'
			},
			'centroid x':{
				'configs':['length units'],
				'units': 'length',
				'description': 'x-coordinate of the edge midpoint.'
			},
			'centroid y':{
				'configs':['length units'],
				'units': 'length',
				'description': 'y-coordinate of the edge midpoint.'
			},
			'length':{
				'configs':['length units'],
				'units': 'length',
				'description': 'Length of the edge.'
			}
		
		},

		'node':{
			'centroid x':{
				'configs':['length units'],
				'units': 'length',
				'description': 'x-coordinate of the node.'
			},
			'centroid y':{
				'configs':['length units'],
				'units': 'length',
				'description': 'y-coordinate of the node.'
			},
			'node order':{
				'configs':[],
				'units': 'count',
				'description': 'Number of edges incident to the node.',
				'discrete': True
			}
		},

		# tissue metrics are computed on a collection of cells, edges, or nodes (see 'collection structure')
		# and compute one or more measurements per timepoint for the collection as a whole
		'tissue':{


			'area':{
				'collection structure': 'cell',
				'configs':['length units'],
				'units': 'length_squared',
				'description': 'Total area of all cells.',
				'time series type': 'single measurement',
			},

			'cluster area':{
				'collection structure': 'cell',
				'configs':['cluster pixel connectivity', 'length units', 'min cells per cluster'],
				'units': 'length_squared',
				'description': 'Area of each cluster, calculated as the sum of areas of its cells. Clusters are computed using connected components and must contain at least min cells per cluster cells.',
				'time series type': 'multiple measurement',
			},

			'mitotic index':{
				'collection structure': 'cell',
				'configs':[],
				'units': None,
				'description': 'Number of dividing cells divided by the number of cells at each timepoint. A division is counted at the last timepoint the dividing cell is present.',
				'time series type': 'single measurement',
			},

			'number of clusters':{
				'collection structure': 'cell',
				'configs':['cluster pixel connectivity', 'min cells per cluster'],
				'units': 'count',
				'description': 'Number of clusters. Clusters are computed using connected components and must contain at least min cells per cluster cells.',
				'time series type': 'single measurement',
				'discrete': True
			},

			'number of cells':{
				'collection structure': 'cell',
				'configs':[],
				'units': 'count',
				'description': 'Number of cells.',
				'time series type': 'single measurement',
				'discrete': True
			},

			'number of divisions':{
				'collection structure': 'cell',
				'configs':[],
				'units': 'count',
				'description': 'Number of dividing cells at each timepoint. A division is counted at the last timepoint the dividing cell is present.',
				'time series type': 'single measurement',
				'discrete': True
			},

			'tissue span':{
				'collection structure': 'cell',
				'configs':['length units',  'reference axis'],
				'units': 'length',
				'description': 'Length of the tissue’s extent along the reference axis.',
				'time series type': 'single measurement'
			},

			'tissue span ratio':{
				'collection structure': 'cell',
				'configs':['reference axis'],
				'units':  'dimensionless ratio',
				'description': 'Ratio of the tissue span parallel to the reference axis to the tissue span perpendicular to the reference axis.',
				'time series type': 'single measurement'
			},

			'tissue length':{
				'collection structure': 'cell',
				'configs':['length units', 'reference axis', 'tissue length measurement', 'tissue length number of lines'],
				'units': {
					'config': 'tissue length measurement',
					'values': {
						'widest line length': 'length',
						'widest line number of cells': 'count',
						'average length': 'length',
						'average number of cells': 'count average'
					}
				},
				'description': 'Computes the tissue length relative to the reference axis. Can be calculated as the single longest line or the average of a user-specified number of equally spaced lines, and as the absolute length of or number of cells along each line.',
				'time series type': 'single measurement'
			},


			'number of edges':{
				'collection structure': 'edge',
				'configs':[],
				'units': 'count',
				'description': 'Number of edges.',
				'time series type': 'single measurement',
				'discrete': True
			},

			'number of nodes':{
				'collection structure': 'node',
				'configs':[],
				'units': 'count',
				'description': 'Number of nodes.',
				'time series type': 'single measurement',
				'discrete': True
			},

		}
	},


	# per lifetime metrics are metrics where one measurement
	# can be made for the each global structure

	'per lifetime':{

		'cell':{
			'distance to reference point':{
				'configs':['length units', 'distance timepoint', 'reference point'],
				'units': 'length',
				'description': 'Distance from the cell centroid to the reference point.'
			},
			'distance to line through reference point':{
				'configs':['distance timepoint', 'length units', 'reference axis', 'reference point'],
				'units': 'length',
				'description': 'Distance from the cell centroid to the line that passes through the reference point and is parallel to the reference axis.'
			},
			'distance to reference axis':{
				'configs':['distance timepoint', 'length units', 'reference axis - line'],
				'units': 'length',
				'description': 'Distance from the cell centroid to the line defined by the reference axis.'
			},
			'lifetime':{
				'configs':['time units'],
				'units': 'time',
				'description': 'Total length of time that the cell is present.'
			},
			'never contacts image border':{
				'configs':[],
				'units': None,
				'description': 'Set to 1 if the cell never touches the image border during the specified timepoint range, otherwise set to 0. Cells adjacent to background pixels still take the value 1.',
				'discrete': True
			},
			'always complete node-edge cell':{
				'configs':[],
				'units': None,
				'description': 'Set to 1 if the cell’s node-edge segmentation is complete in every timepoint in which it is detected, otherwise set to 0. A cell is a complete node-edge cell if its node-edge segmentation has the same number of nodes and edges, and at least 3 of each (it forms a closed polygon).',
				'discrete': True
			},
			'never contacts image border or background':{
				'configs':[],
				'units': None,
				'description': 'Set to 1 if the cell is an interior cell in every timepoint in which it is detected, otherwise set to 0. A cell is an interior cell if its instance segmentation has no pixel adjacent to the background or the border of the image.',
				'discrete': True
			},
			'time of appearance':{
				'configs':['time units', 'ignore divisions', 'ignore structures in first timepoint', 'interior cell criteria'],
				'units': 'time',
				'description': 'The first timepoint a cell is detected.'
			},
			'time of disappearance':{
				'configs':['time units', 'ignore divisions', 'ignore structures in last timepoint', 'interior cell criteria'],
				'units': 'time',
				'description': 'The last timepoint a cell is detected.'
			},
			'time of division':{
				'configs':['time units'],
				'units': 'time',
				'description': 'The last timepoint a cell is detected before a division.'
			},
			'time of appearance from division':{
				'configs':['time units'],
				'units': 'time',
				'description': 'The first timepoint a cell is detected after a division.'
			},
			'track speed':{
				'configs':['length units', 'time units'],
				'units': 'length per time rate',
				'description': 'The cell track distance divided by the time in a specified time window.'
			},
			'track velocity':{
				'configs':['length units', 'reference axis - projection', 'time units'],
				'units': 'length per time rate',
				'description': 'Magnitude of the track displacement vector projected onto the reference axis, divided by the time in a specified time window.'
			},
			'track extension velocity':{
				'configs':['length units', 'reference axis', 'reference point', 'use reference point', 'time units'],
				'units': 'length per time rate',
				'description': 'Rate of change of the distance between the cell centroid and the reference axis within a specified time window. Positive values indicate movement away from the reference axis and negative values indicate movement toward it.'
			},
			'track angle':{
				'configs':['angle range', 'angle units', 'reference axis'],
				'units': 'angle',
				'description': 'Angle of the cell track displacement vector relative to the reference axis.'
			},
			'track displacement':{
				'configs':['length units', 'reference axis - projection'],
				'units': 'length',
				'description': 'Magnitude of the cell track displacement vector, projected onto the reference axis.'
			},
			'track distance':{
				'configs':['length units'],
				'units': 'length',
				'description': 'Total distance traveled by the cell between specified timepoints. Calculated as the sum of the distances between the cell centroids in consecutive timepoints.'
			},
			'track straightness':{
				'configs':[],
				'units':  'dimensionless ratio',
				'description': 'Ratio of the track displacement to the track distance.'
			},
		},

		'edge':{
			'lifetime':{
				'configs':['time units'],
				'units': 'time',
				'description': 'Total length of time that the edge is present.'
			},

			'time of appearance':{
				'configs':['time units', 'ignore structures in first timepoint'],
				'units': 'time',
				'description': 'Timepoint in which the edge is first detected.'
			},

			'time of disappearance':{
				'configs':['time units', 'ignore structures in last timepoint'],
				'units': 'time',
				'description': 'Timepoint in which the edge is last detected.'
			},

		},

		'node':{
			'lifetime':{
				'configs':['time units'],
				'units': 'time',
				'description': 'Total length of time that the node is present.'
			},
			'time of appearance':{
				'configs':['time units', 'ignore structures in first timepoint'],
				'units': 'time',
				'description': 'Timepoint in which the node is first detected.'
			},
			'time of disappearance':{
				'configs':['time units', 'ignore structures in last timepoint'],
				'units': 'time',
				'description': 'Timepoint in which the node is last detected.'
			},

		},

		'tissue':{},

	},





}

'''
metric type configs are configurations that are applied to all metrics of a certain type of metric

'''

metric_type_configs = {

	'per timepoint':['exclude exterior structures', 'exclude incomplete node-edge structures', 'rate of change', 'rate of change - time units', 'rate of change - window size'],

	'per lifetime':['complete tracks only', 'min timepoints', 'timepoint ID first', 'timepoint ID last', 'use data specs t0 and t_final'],

}


metric_configs = {


	'angle range':{
		'value': '0 to 90',
		'description': 'Range of angle values used to output metrics, specified in degrees (0 to 90, 0 to 180, -90 to 90).',
		'type': 'enum string',
		'enum values': ['0 to 90', '-90 to 90', '0 to 180'],
	},

	'angle units':{
		'value': 'degrees',
		'description': 'Units for angle measurements.',
		'type': 'enum string',
		'enum values': ['degrees', 'radians'],
	},

	'aspect ratio weighting':{
		'value': False,
		'description': 'Enables use of a weighting factor (κ) to adjust the alignment index equation for cell aspect ratio (see alignment index above).',
		'type': 'boolean'
	},

	'aspect ratio weighting factor':{
		'value': 2,
		'description': 'Factor (κ) that corresponds to the aspect ratio that yields a weighting of 0.99 and is exponentially scaled to 0 at an aspect ratio of 1.',
		'type': 'float',
		'min': 1
	},

	'cluster pixel connectivity':{
		'value': 4,
		'description': 'Pixel connectivity to use when computing clusters (4 or 8).',
		'type': 'enum string',
		'enum values': ['4', '8'],
	},

	'complete tracks only':{
		'value': False,
		'description': 'Only computes metric for structures present for entire specified timepoint range.',
		'type': 'boolean'
	},

	'exclude exterior structures':{
		'value': False,
		'description': 'If true, excludes cells that contact the image border or background pixels (for cell measurements), and excludes edges and nodes that contact at least one cell that contacts the image border or background pixels (for edge and node measurements).',
		'type': 'boolean'
	},

	'exclude incomplete node-edge structures':{
		'value': False,
		'description': 'If true, excludes cells with incomplete node-edge segmentation, and excludes edges and nodes that contact cells with incomplete node-edge segmentation.',
		'type': 'boolean'
	},

	'ignore divisions':{
		'value': False,
		'description': 'For time of appearance and disappearance, excludes cells that appear or disappear due to cell division. Only divisions marked with a divide forced track are counted; tracking does not detect divisions on its own (see the Tracking section of the user guide).',
		'type': 'boolean'
	},

	'ignore structures in first timepoint':{
		'value': False,
		'description': 'If true, excludes structures that exist in the first timepoint.',
		'type': 'boolean'
	},

	'ignore structures in last timepoint':{
		'value': False,
		'description': 'If true, excludes structures that exist in the last timepoint.',
		'type': 'boolean'
	},

	'interior cell criteria':{
		'value': 0,
		'description': 'For time of appearance and disappearance, number of consecutive timepoints a cell must not contact the image border or background pixels immediately after appearance or immediately before disappearance to be counted.',
		'type': 'int',
		'min': 0
	},

	'length units':{
		'value': 'microns',
		'description': 'Units for length measurements (microns or pixels).',
		'type': 'enum string',
		'enum values': ['microns', 'pixels'],
	},

	'min cells per cluster':{
		'value': 1,
		'description': 'Minimum number of cells in a group to be considered a cluster. Groups are identified by connected-component labeling: cells are grouped together if they are touching, based on the cluster pixel connectivity configuration.',
		'type': 'int',
		'min': 1
	},

	'min timepoints':{
		'value': 0,
		'description': 'Minimum number of timepoints a structure must be present for the measurement to be computed.',
		'type': 'int',
		'min': 0
	},

	'neighbors min adjacent pixels':{
		'value': 4,
		'description': 'Minimum number of adjacent pixels required for a cell to be considered a neighbor. Only used for metrics computed on the instance segmentation.',
		'type': 'int',
		'min': 1
	},

	'rate of change':{
		'value': False,
		'description': 'If true, computes the central difference rate of change.',
		'type': 'boolean'
	},

	'rate of change - time units':{
		'value': 'seconds',
		'description': 'Time units used when computing rate of change.',
		'type': 'enum string',
		'enum values': ['timepoints', 'seconds', 'minutes', 'hours', 'days'],
	},

	'rate of change - window size':{
		'value': 1,
		'description': 'Time window size used to compute the rate of change.',
		'type': 'int',
		'min': 1
	},

	'reference axis':{
		'value': 'horizontal',
		'description': 'Angle metrics are measured relative to this axis; span metrics are projected along this axis.',
		'type': 'reference axis',
	},

	'reference axis - line':{
		'value': '',
		'description': 'Reference axis whose infinite line is used for distance to reference axis. If none is chosen, the metric is NaN.',
		'type': 'annotated reference axis',
	},

	'reference axis - projection':{
		'value': 'none',
		'description': 'Axis to compute projection for metrics that compute vector magnitudes. If none is chosen, the original vector magnitude is used.',
		'type': 'reference axis - projection',
	},

	'reference point':{
		'value': 'center',
		'description': 'Reference point used to compute distances.',
		'type': 'reference point',
	},

	'segmentation type':{
		'value': 'instance',
		'description': 'Segmentation type used to compute the metric (instance or node-edge).',
		'type': 'enum string',
		'enum values': ['instance', 'node-edge'],
	},

	'distance timepoint':{
		'value': 'tfinal',
		'description': 'Timepoint at which distance metrics are computed: t0 or tfinal of the specified timepoint range (cells not present at that timepoint are excluded), or cell first or cell last, the first or last timepoint the cell exists within the range.',
		'type': 'enum string',
		'enum values': ['t0', 'tfinal', 'cell first', 'cell last'],
	},

	'time units':{
		'value': 'timepoints',
		'description': 'Units for time measurements (timepoints, seconds, minutes, hours, days).',
		'type': 'enum string',
		'enum values': ['timepoints', 'seconds', 'minutes', 'hours', 'days'],
	},

	'timepoint ID first':{
		'value': 1,
		'description': 'First timepoint used to compute the metric.',
		'type': 'int',
		'min': 1
	},

	'timepoint ID last':{
		'value': 1,
		'description': 'Last timepoint used to compute the metric.',
		'type': 'int',
		'min': 1
	},

	'tissue length measurement':{
		'value': 'widest line length',
		'description': 'Measurement returned for tissue length. Either the length of the line, or the number of cells the line passes through, measured on the widest line or averaged over tissue length number of lines equally spaced lines.',
		'type': 'enum string',
		'enum values': ['widest line length', 'widest line number of cells', 'average length', 'average number of cells'],
	},

	'tissue length number of lines':{
		'value': 10,
		'description': 'Number of equally spaced lines used to calculate tissue length.',
		'type': 'int',
		'min': 1
	},

	'use data specs t0 and t_final':{
		'value': True,
		'description': 'If true, sets t0 as the first timepoint ID and t_final as the last timepoint ID.',
		'type': 'boolean',
	},

	'use reference point':{
		'value': False,
		'description': 'For track extension velocity: if true, the reference axis is shifted to pass through the reference point while keeping its slope. If false, the reference axis keeps its own position. Has no effect for horizontal, vertical, or perpendicular reference axes, which are always positioned through the reference point.',
		'type': 'boolean',
	},

}


def metric_units(metric_type, structure, metric_name, metric_configs):

	'''
	returns the unit type of a metric

		- most metrics have a fixed unit type
		- metrics whose unit type depends on a config store their units as a dict
		of the config name and a unit type for each of that config's values

	'''

	units = metrics[metric_type][structure][metric_name]['units']

	# unit type depends on a config value
	if isinstance(units, dict):
		return units['values'].get(metric_configs[units['config']])

	return units



# structures whose metrics are computed on a collection of a different structure.
# for these structures each metric specifies the structure of the collection
# it is computed on with its 'collection structure' key.
collection_derived_structures = ['tissue']

# plot types for structures whose supported plot types differ from the metric type's
structure_plot_types = {
	'tissue':['time series']
}


def is_collection_derived_structure(structure):

	'''
	returns True if metrics of the structure are computed on a collection of another structure

	'''

	return structure in collection_derived_structures


def plot_types(metric_type, structure):

	'''
	returns the plot types allowed for the metric type and structure

	'''

	if structure in structure_plot_types:
		return structure_plot_types[structure]

	return metric_plot_types[metric_type]


def type_configs(metric_type, structure):

	'''
	returns the metric type configs that apply to the metric type and structure

		- metrics of collection derived structures are not computed on individual
		structures so none of the metric type configs apply

	'''

	if is_collection_derived_structure(structure):
		return []

	return metric_type_configs[metric_type]


def metric_names(metric_type, structure, collection_structure=None):

	'''
	returns sorted metric names for the metric type and structure

		- for collection derived structures only metrics computed on
		the collection structure are returned

	'''

	structure_metrics = metrics[metric_type][structure]

	if is_collection_derived_structure(structure) and collection_structure is not None:
		return sorted(name for name, metric in structure_metrics.items() if metric['collection structure'] == collection_structure)

	return sorted(structure_metrics.keys())


def collection_structure(metric_type, structure, metric_name):

	'''
	returns the structure of the collection a metric is computed on

		- for structures that are not collection derived this is the structure

	'''

	if is_collection_derived_structure(structure):
		return metrics[metric_type][structure][metric_name]['collection structure']

	return structure
