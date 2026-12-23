import numpy as np
import scipy.stats
import skimage
import itertools
import math
import time
import matplotlib.pyplot as plt
import math
import re

from scipy.stats import mode
from os import listdir, rename
from os.path import join
from numba import jit
from numpy.lib.stride_tricks import as_strided
from scipy import spatial, ndimage
from skimage import io
from scipy.ndimage.measurements import label
from scipy.sparse import csr_matrix
from shapely import geometry
import matplotlib.ticker as ticker

# largest cell id that can be stored (instance segmentations are saved as 16-bit)
MAX_CELL_ID = 2**16 - 1


def display_distribution_plot(
	plot_type,
	data,
	labels,
	title=None,
	data_label=None,
	normalize=False,
	bins=None,
	bins_type='default',
	bins_min=None,
	bins_max=None,
	stacked=False,
	fill=False,
	alpha=None,
	legend=True,
	discrete=False,
	box_plot_orientation='vertical',
	box_plot_notch=None,
	box_plot_display_outliers=False,
	angle_range='0 to 180',
	angle_units='degrees',
):

	'''
	displays distribution plot

	'''

	# normalize data so bins sum to 100%
	weights = None
	if normalize:
		weights = []
		for data_row in data:
			n_values = np.count_nonzero(np.isfinite(data_row))
			weights.append(100*np.ones(n_values)/n_values)

	# plot type can be histogram, box, violin, polar
	if plot_type == 'histogram':

		# y label
		y_label = 'percent' if normalize else 'frequency'

		# display histogram
		display_histogram_plot(
			data=data,
			labels=labels,
			title=title,
			x_label=data_label,
			y_label=y_label,
			weights=weights,
			discretize_bins=discrete,
			bins=bins,
			bins_type=bins_type,
			bins_min=bins_min,
			bins_max=bins_max,
			stacked=stacked,
			fill=fill,
			alpha=alpha,
			legend=legend
		)

	elif plot_type == 'box':

		# display box plot
		display_box_plot(
			data=data,
			labels=labels,
			title=title,
			data_label=data_label,
			orientation=box_plot_orientation,
			notch=box_plot_notch,
			display_outliers=box_plot_display_outliers,
			fill=fill,
			alpha=alpha,
			legend=legend
		)

	elif plot_type == 'violin':

		# display violin plot
		display_violin_plot(
			data=data,
			labels=labels,
			title=title,
			data_label=data_label,
			orientation=box_plot_orientation,
			fill=fill,
			alpha=alpha,
			legend=legend
		)

	elif plot_type == 'polar':

		# y label
		y_label = 'percent' if normalize else 'frequency'

		# display polar plot
		display_polar_plot(
			data=data,
			labels=labels,
			title=title,
			y_label=y_label,
			bins=bins,
			normalize=normalize,
			alpha=alpha,
			legend=legend,
			angle_range=angle_range,
			angle_units=angle_units				
		)
	


def compute_changed_instances(old_seg, new_seg, iou_threshold):

	'''
	computes changed instances in segmentation

	'''

	# flatten segmentations
	flat_old, flat_new = old_seg.ravel(), new_seg.ravel()

	# get max ids + 1 for join array
	max_old, max_new = int(flat_old.max()) + 1, int(flat_new.max()) + 1

	# create matrix of pixel overlap: joint[old_id, new_id]
	joint = np.zeros((max_old, max_new), dtype=np.int32)
	np.add.at(joint, (flat_old, flat_new), 1)

	# remove background
	joint[0, :] = 0 
	joint[:, 0] = 0

	# compute areas of each cell
	old_areas = np.bincount(flat_old, minlength=max_old)
	new_areas = np.bincount(flat_new, minlength=max_new)

	# compute IoUs
	union = old_areas[:, None] + new_areas[None, :] - joint
	iou = np.zeros_like(joint, dtype=np.float32)
	valid_union = union > 0
	iou[valid_union] = joint[valid_union] / union[valid_union]

	# get best match for each new ID
	best_old_ids = iou.argmax(axis=0)        # [new_id] -> best old_id
	best_ious = iou.max(axis=0)              # [new_id] -> best IoU

	new_ids = np.arange(max_new)
	valid_new_mask = (new_ids != 0)

	# find all candidate matches above threshold
	candidate_old, candidate_new = np.nonzero(iou >= iou_threshold)
	candidate_ious = iou[candidate_old, candidate_new]

	# sort by IoU descending
	order = np.argsort(-candidate_ious)
	candidate_old = candidate_old[order]
	candidate_new = candidate_new[order]

	# assign matches greedily, one-to-one
	matched_old = set()
	matched_new = set()
	matched_pairs = []

	for o, n in zip(candidate_old, candidate_new):
		if o not in matched_old and n not in matched_new:
			matched_pairs.append((o, n))
			matched_old.add(o)
			matched_new.add(n)

	matched_ids_array = np.array(matched_pairs, dtype=int)

	# if no matched ids
	if matched_ids_array.size == 0:
		matched_old_ids = np.array([], dtype=int)
		matched_new_ids = np.array([], dtype=int)
	else:
		# recover matched_old_ids and matched_new_ids for backward compatibility
		matched_old_ids = matched_ids_array[:, 0]
		matched_new_ids = matched_ids_array[:, 1]

	# unmatched new ids
	all_new_ids = np.unique(new_seg)
	all_new_ids = all_new_ids[all_new_ids != 0]
	unmatched_new_ids = np.setdiff1d(all_new_ids, matched_new_ids, assume_unique=True)

	# compute best match for each old ID (now to detect disappeared cells)
	best_new_ids = iou.argmax(axis=1)        # [old_id] -> best new_id
	best_ious_old = iou.max(axis=1)          # [old_id] -> best IoU

	old_ids = np.arange(max_old)
	valid_old_mask = (old_ids != 0)
	old_matched_mask = (best_ious_old >= iou_threshold) & valid_old_mask
	matched_old_ids_final = old_ids[old_matched_mask]

	all_old_ids = np.unique(old_seg)
	all_old_ids = all_old_ids[all_old_ids != 0]
	unmatched_old_ids = np.setdiff1d(all_old_ids, matched_old_ids_final, assume_unique=True)

	return matched_ids_array, unmatched_new_ids, unmatched_old_ids



def display_box_plot(
	data,
	labels=None,
	title=None,
	data_label=None,
	legend=False,
	notch=False,
	orientation='vertical',
	display_outliers=True,
	fill=True,
	alpha=None

):

	'''
	displays a box plot

	'''

	# create figure and
	fig = plt.figure()
	ax = plt.gca()


	# remove nan
	data = [[x for x in row if not math.isnan(x)] for row in data]

	# plot boxplot
	box = ax.boxplot(
		data, 
		tick_labels=labels,
		orientation=orientation,
		notch=notch,
		sym=None if display_outliers else '',
		patch_artist=fill,
		showmeans=True,
		medianprops=dict(color='black', linewidth=1),
		meanprops=dict(
			marker='+', 
			markerfacecolor='black', 
			markeredgecolor='black',
			markersize=8
		)
	)

	# rotate data labels
	if orientation == 'vertical':
		plt.xticks(np.arange(1, len(data)+1), labels, rotation=45, ha='right')

	# set fill color
	if fill:
		cmap = plt.cm.tab10
		n_boxes = len(data)
		colors = [cmap(i % 10) for i in range(n_boxes)]
		for patch, color in zip(box['boxes'], colors):
			patch.set_facecolor(color)
			if alpha is not None:
				patch.set_alpha(alpha)

	# display legend
	if legend:
		plt.legend(
			box['boxes'],
			labels,
			loc='best'
		)
	
	# title and labels
	plt.title(title, fontsize=5)

	# set data label
	if orientation == 'vertical':
		plt.ylabel(data_label, labelpad=20)
	elif orientation == 'horizontal':
		plt.xlabel(data_label, labelpad=20)

	# tight layout		
	plt.tight_layout()

	# display plot
	plt.show()


def display_violin_plot(
	data,
	labels=None,
	title=None,
	data_label=None,
	legend=False,
	orientation='vertical',
	fill=True,
	alpha=None
):

	'''
	displays a violin plot

	'''

	# create figure and
	fig = plt.figure()
	ax = plt.gca()

	#remove all nans
	data = [np.array(group_data)[np.isfinite(group_data)] for group_data in data]

	# filter out empty arrays and corresponding labels
	data_nonempty = []
	labels_nonempty = []

	for d, l in zip(data, labels):
		if d.size > 0:
			data_nonempty.append(d)
			labels_nonempty.append(l)

	data = data_nonempty
	labels = labels_nonempty

	# plot boxplot
	vp = ax.violinplot(
		data, 
		orientation=orientation
	)

	vp['cbars'].set_color('black')
	vp['cmins'].set_color('black')
	vp['cmaxes'].set_color('black')

	# rotate data labels
	if orientation == 'vertical':
		plt.xticks(np.arange(1, len(data)+1), labels, rotation=45, ha='right')


	# color
	if fill:
		cmap = plt.cm.tab10
		n_boxes = len(data)
		colors = [cmap(i % 10) for i in range(n_boxes)]
		for patch, color in zip(vp['bodies'], colors):
			patch.set_facecolor(color)
			patch.set_edgecolor('black')

	# transparency
	if alpha is not None:
		for patch in vp['bodies']:
			patch.set_alpha(alpha)


	# display legend
	if legend:
		plt.legend(
			vp['bodies'],
			labels,
			loc='best'
		)
	
	# title and labels
	plt.title(title, fontsize=5)

	# set data label
	if orientation == 'vertical':
		plt.ylabel(data_label, labelpad=20)
	elif orientation == 'horizontal':
		plt.xlabel(data_label, labelpad=20)

	# tight layout		
	plt.tight_layout()

	# display plot
	plt.show()


def display_line_plot(
	x,
	y,
	labels=None,
	x_label=None,
	y_label=None,
	title=None,
	y_err=None,
	integer_time_labels_only=False,
	invert_x_axis=False,
	legend=False,
	marker=None,
	linestyle='-'
):


	'''
	generic function to plot time series data

		- x and y are 2d lists, one row for each line plot

	'''

	# instantiate figure and axis
	# create figure and
	fig = plt.figure()
	ax = plt.gca()

	# create line plots
	for i, (x_row, y_row) in enumerate(zip(x, y)):

		if isinstance(y_row, float):
			continue

		if len(x_row) != len(y_row):
			continue

		ax.errorbar(
			x_row,
			y_row,
			yerr=y_err[i] if y_err is not None and len(y_err) > 0 else None,
			marker=marker,
			label=labels[i] if labels is not None else None,
			linestyle=linestyle
		)

	# legend
	if legend:
		plt.legend()
	
	# only show integers on timepoint axis
	if integer_time_labels_only:
		ax.xaxis.set_major_locator(ticker.MaxNLocator(integer=True))

	# invert x axis
	if invert_x_axis:
		plt.gca().invert_xaxis()


	# x-axis limit
	if len(x) > 0:
		all_x = np.concatenate(x)
		if np.count_nonzero(~np.isnan(all_x)) > 0:
			min_x, max_x = np.nanmin(all_x), np.nanmax(all_x)
			x_range = max_x - min_x
			plt.xlim(min_x - x_range*.05, max_x + x_range*.05)

	# title and labels
	plt.title(title, fontsize=5)
	plt.xlabel(x_label, labelpad=20)
	plt.ylabel(y_label, labelpad=20)
	
	# tight layout
	plt.tight_layout()

	# show plot
	plt.show()


def compute_angle_for_polar_plot(
	angle_range,
	angle_units
):

	'''
	compute angle info for polar plots

	'''

	# get angle ranges and x ticks
	if angle_range == '0 to 90':
		theta_min = 0
		theta_max = 90
		if angle_units == 'radians':
			angle_min = 0
			angle_max = np.pi/2
		else:
			angle_min, angle_max = theta_min, theta_max
	elif angle_range == '-90 to 90':
		theta_min = -90
		theta_max = 90
		if angle_units == 'radians':
			angle_min = -1*np.pi/2
			angle_max = np.pi/2
		else:
			angle_min, angle_max = theta_min, theta_max
	elif angle_range == '0 to 180':
		theta_min = 0
		theta_max = 180
		if angle_units == 'radians':
			angle_min = 0
			angle_max = np.pi
		else:
			angle_min, angle_max = theta_min, theta_max

	return theta_min, theta_max, angle_min, angle_max


def convert_angles_for_polar_plot(
	angles,
	metric_angle_range,
	metric_angle_units,
	angle_range,
	angle_units
):

	'''
	converts angles from the range and units of the metric
	to the range and units of the polar plot

	'''

	# get limits of metric and plot
	_, _, metric_angle_min, metric_angle_max = compute_angle_for_polar_plot(metric_angle_range, metric_angle_units)
	_, _, angle_min, angle_max = compute_angle_for_polar_plot(angle_range, angle_units)

	# metrics are rounded so can be slightly past the limits (e.g. 1.5708 > pi/2)
	angles = np.clip(np.array(angles, dtype=float), metric_angle_min, metric_angle_max)

	# convert to range and units of plot
	if (metric_angle_range, metric_angle_units) != (angle_range, angle_units):
		if metric_angle_units == 'radians':
			angles = np.round(np.rad2deg(angles), 3)
		angles = np.array([convert_angle_for_configs(angle_degrees, angle_range, angle_units) for angle_degrees in angles])

	return np.clip(angles, angle_min, angle_max)


def display_polar_plot(
	data,
	labels=None,
	title=None,
	y_label=None,
	bins=None,
	normalize=False,
	alpha=None,
	legend=False,
	angle_range='0 to 90',
	angle_units='degrees'
):


	'''
	create polar plot

	'''

	# remove all nans
	data = [np.array(group_data)[np.isfinite(group_data)] for group_data in data]

	# filter out empty arrays and corresponding labels
	data_nonempty = []
	labels_nonempty = []

	for d, l in zip(data, labels):
		if d.size > 0:
			data_nonempty.append(d)
			labels_nonempty.append(l)

	data = data_nonempty
	labels = labels_nonempty

	# compute angle info
	theta_min, theta_max, angle_min, angle_max = compute_angle_for_polar_plot(angle_range, angle_units)

	# y label
	if y_label is None:
		y_label = 'percent' if normalize else 'frequency'

	# handle bins input
	if bins is None:
		# default behavior
		bin_size = 5 if angle_units == 'degrees' else np.pi/36
		bins = np.arange(angle_min, angle_max + bin_size, bin_size)
	elif isinstance(bins, int):
		# bins = number of bins
		bins = np.linspace(angle_min, angle_max, bins + 1)
	else:
		# assume bins is already array of edges
		bins = np.asarray(bins)

	# compute bin size (needed later)
	bin_size = np.diff(bins).mean()

	# create polar figure
	fig, ax = plt.subplots(subplot_kw={'projection': 'polar'})

	# use custom color palettes
	colors = plt.cm.tab10.colors

	# iterate through each dataset
	color_idx = 0
	for data_row, label in zip(data, labels):

		# get metric and create histogram
		hist, bin_edges = np.histogram(
			data_row, 
			bins=bins
		)

		# Normalize if needed
		if normalize:
			hist = hist / hist.sum() * 100  # convert to percentage

		bin_centers = bin_edges[:-1] + bin_size / 2
		width = bin_size

		if angle_units == 'degrees':
			bin_centers = np.deg2rad(bin_centers)
			width = np.deg2rad(bin_size)

		# create bar plot
		ax.bar(
			bin_centers,
			hist,
			width=width,
			edgecolor='black',
			align='center',
			label=label,
			color=colors[color_idx % len(colors)],
			alpha=alpha
		)

		# increment color index
		color_idx += 1

	# add legend
	if legend:
		ax.legend(loc='upper right', bbox_to_anchor=(1.1, 1.1))


	# starts at 0 deg and counterclockwise
	ax.set_theta_zero_location("E")
	ax.set_theta_direction(1)

	# angle range
	ax.set_thetamin(theta_min)
	ax.set_thetamax(theta_max)

	# set ticks
	if angle_units == 'radians':
		if angle_range == '0 to 90':
			tick_locs = np.linspace(0, np.pi/2, 7)
			tick_labels = [r"$0$", r"$\frac{\pi}{12}$", r"$\frac{\pi}{6}$", r"$\frac{\pi}{4}$", r"$\frac{\pi}{3}$", r"$\frac{5\pi}{12}$", r"$\frac{\pi}{2}$"]
		elif angle_range == '-90 to 90':
			tick_locs = np.linspace(-np.pi/2, np.pi/2, 7)
			tick_labels = [r"$\frac{-\pi}{2}$", r"$\frac{-\pi}{3}$", r"$\frac{-\pi}{6}$", r"$0$", r"$\frac{\pi}{6}$", r"$\frac{\pi}{3}$", r"$\frac{\pi}{2}$"]
		elif angle_range == '0 to 180':
			tick_locs = np.linspace(0, np.pi, 7)
			tick_labels = [r"$0$", r"$\frac{\pi}{6}$", r"$\frac{\pi}{3}$", r"$\frac{\pi}{2}$", r"$\frac{2\pi}{3}$", r"$\frac{5\pi}{6}$", r"$\pi$"]
		ax.set_xticks(tick_locs)
		ax.set_xticklabels(tick_labels)

	# y label
	if y_label is not None:
		r_max = np.max(hist)
		if angle_range == '0 to 90':
			ax.text(-np.deg2rad(20), r_max/3, y_label, fontsize=10)
		elif angle_range == '-90 to 90':
			ax.text(-np.deg2rad(140), r_max/3, y_label, rotation=90, fontsize=10)
		elif angle_range == '0 to 180':
			ax.text(-np.deg2rad(40), r_max/3, y_label, fontsize=10)

	# display
	plt.title(title, fontsize=5)
	plt.show()


def display_histogram_plot(
	data,
	labels=None,
	title=None,
	x_label=None,
	y_label=None,
	bins=None,
	bins_type='default',
	bins_min=None,
	bins_max=None,
	discretize_bins=False,
	stacked=False,
	fill=True,
	alpha=None,
	legend=False,
	normalize=False,
	weights=None,
	integer_time_labels_only=False,
):

	'''
	displays a histogram plot

	'''

	# create figure and
	fig = plt.figure()
	ax = plt.gca()

	# remove all nans
	data = [np.array(group_data)[np.isfinite(group_data)] for group_data in data]

	# if weights are not provided and need to normalize
	if weights is None and normalize:
		weights = []
		for group_data in data:
			group_weights = np.ones_like(group_data) / len(group_data)
			weights.append(group_weights)

	# create custom bins if specified
	if bins_type == 'custom':

		# create bins number of bins between min and max
		bins = np.linspace(bins_min, bins_max, bins + 1)


	elif discretize_bins:

		# create discrete bins for discrete metrics
		concatenated_data = np.concatenate(data)
		if len(concatenated_data) != 0:
			min_val, max_val = np.min(concatenated_data), np.max(concatenated_data)
			bins = np.arange(min_val - 0.5, max_val + 1.5, 1)

	# plot histogram
	counts, bin_edges, _ = ax.hist(
		data, 
		weights=weights,
		bins=bins,
		label=labels,
		stacked=stacked,
		fill=fill,
		alpha=alpha
	)


	# set axis labels
	if bins_type == 'discrete':
		bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])
		ax.set_xticks(bin_centers)
		ax.set_xticklabels(bin_centers.astype(int))
	else:

		bin_centers = 0.5 * (bin_edges[:-1] + bin_edges[1:])

		bin_labels = []
		for i in range(len(bin_edges) - 1):
			bin_label = f"[{bin_edges[i]:g}–{bin_edges[i+1]:g}]" if i == len(bin_edges)-2 else f"[{bin_edges[i]:g}–{bin_edges[i+1]:g})"
			bin_labels.append(bin_label)

		ax.set_xticks(bin_centers)
		ax.set_xticklabels(bin_labels, rotation=45, ha="right")



	# display legend
	if legend:
		plt.legend()
	
	# title and labels
	plt.title(title, fontsize=5)
	plt.xlabel(x_label, labelpad=20)

	if y_label is None:
		y_label = 'percent' if normalize else 'frequency'
	plt.ylabel(y_label, labelpad=20)

	# set y lim (stacked bars can add up to more than 100%)
	if weights is not None:
		ax.set_ylim(0, max(105, 1.05*np.max(counts)))

	# tight layout		
	plt.tight_layout()

	# display plot
	plt.show()


def aggregate_metrics(
	metrics, 
	aggregate_function, 
	axis=0
):

	'''
	aggregates metrics across dimensions

	'''

	# convert to numpy array
	metrics = np.array(metrics)

	if len(metrics) == 0:
		return np.nan


	# apply aggregate functions
	if aggregate_function == 'mean':	
		aggregated_metrics = np.nanmean(metrics, axis=axis)
	elif aggregate_function == 'median':
		aggregated_metrics = np.nanmedian(metrics, axis=axis)
	elif aggregate_function == 'mode':
		aggregated_metrics = mode(metrics, axis=axis, nan_policy='omit').mode
	elif aggregate_function == 'max':
		aggregated_metrics = np.nanmax(metrics, axis=axis)
	elif aggregate_function == 'min':
		aggregated_metrics = np.nanmin(metrics, axis=axis)
	elif aggregate_function == 'variance':
		aggregated_metrics = np.nanvar(metrics, axis=axis, ddof=1)
	elif aggregate_function == 'standard deviation':
		aggregated_metrics = np.nanstd(metrics, axis=axis, ddof=1)
	elif aggregate_function == 'standard error':
		aggregated_metrics = np.nanstd(metrics, axis=axis, ddof=1) /  np.sqrt(np.count_nonzero(~np.isnan(metrics), axis=axis))
	elif aggregate_function == 'count':
		aggregated_metrics = np.count_nonzero(~np.isnan(metrics), axis=axis)
	elif aggregate_function == 'coefficient of variation':
		aggregated_metrics = np.nanstd(metrics, axis=axis, ddof=1) / np.nanmean(metrics, axis=axis)
	elif aggregate_function == 'sum':
		aggregated_metrics = np.nansum(metrics, axis=axis)


	# flatten if 2 dimensions
	if metrics.ndim == 2:
		aggregated_metrics = aggregated_metrics.flatten()
	
	return aggregated_metrics


def max_consecutive_true_values(array):

	'''
	given a 2d array finds the maximum number of consecutive trues in each row

	'''

	# convert array to integers
	array_integers = array.astype(int)

	# pad the array to handle boundaries at both ends (pad with 0s)
	padded = np.pad(
		array_integers, 
		((0, 0), (1, 1)),
		mode='constant', 
		constant_values=0
	)

	# Find where the value changes (diff == 1 or diff == -1)
	diff = np.diff(padded, axis=1)

	# find where blocks start (diff will be equal to 1 because of 1 - 0)
	# find where blocks end (diff will be equal to -1 because of 0 -1), ends columns will be one higher index
	# both return type of row and column coords of starts and ends
	starts = np.where(diff == 1)
	ends = np.where(diff == -1)

	# compute the lengths by subtracting column indices
	lengths = ends[1] - starts[1]

	#keep track of max consecutive lengths
	max_consecutive_lengths = np.zeros(len(array)).astype(int)
	
	# iterate through lengths
	for len_idx, length in enumerate(lengths):

		# get which row
		r_idx = starts[0][len_idx]

		# set max consecutive
		max_consecutive_lengths[r_idx] = max(length, max_consecutive_lengths[r_idx])

	return max_consecutive_lengths


def get_boundary_pixels(image, unique=False):

	'''
	gets boundary pixels of image

	'''

	# Get the shape of image
	rows, cols = image.shape

	# Extract the boundary pixels 
	top_row = image[0, :]  #
	bottom_row = image[rows - 1, :]  
	left_column = image[1:rows-1, 0]  
	right_column = image[1:rows-1, cols - 1] 
    
	# Concatenate all boundary pixels
	boundary_pixels = np.concatenate([top_row, bottom_row, left_column, right_column])

	# Get unique boundary pixels
	if unique:
		boundary_pixels = np.unique(boundary_pixels)

	return boundary_pixels



def get_non_overlapping_contiguous_subsets(lst):

	'''
	non overlapping subsets
	
	'''

	subsets = []
	temp = []  # Temporary list to hold the current consecutive subset

	for i in range(len(lst)):
		if not temp:  # If temp is empty, start a new subset
			temp.append(lst[i])
		elif lst[i] == temp[-1] + 1:  # Check if the current element is consecutive
			temp.append(lst[i])
		else:
			# If we found a break, check if the current sequence has at least 2 elements
			if len(temp) > 1:
				subsets.append(temp)
			temp = [lst[i]]  # Start a new subset

	# Don't forget to check the last sequence after the loop ends
	if len(temp) > 1:
		subsets.append(temp)

	return subsets

def parse_timepoints_text(timepoints_text):

	'''
	parses timepoints text to get timepoint ids

	'''

	# strip white space
	timepoints_text = timepoints_text.strip()

	if timepoints_text == 'all':
		return 'all'

	# separate based on comma
	timepoint_ids = []
	elements = timepoints_text.split(',')
	for element in elements:
		
		# can either be a range or a value
		if '-' in element:
			range_bounds = element.split('-')
			min_timepoint_id, max_timepoint_id = range_bounds[0], range_bounds[1]

			# convert to ints
			min_timepoint_id, max_timepoint_id = int(min_timepoint_id), int(max_timepoint_id)

			timepoint_ids += list(range(int(min_timepoint_id), int(max_timepoint_id)+ 1))
		else:

			# single element
			timepoint_ids.append(element)


	# convert to ints
	timepoint_ids = [int(x) for x in timepoint_ids]

	# remove duplicates
	timepoint_ids = list(set(timepoint_ids))

	# make sure sorted
	timepoint_ids.sort()

	return timepoint_ids


def compress_integer_list(nums):

	'''
	compress integer list

	'''

	if nums == 'all':
		return nums

	if len(nums) == 0:
		return ''

	nums = sorted(set(nums))  # Sort and remove duplicates
	result = []
	start = nums[0]
	prev = nums[0]

	for num in nums[1:]:
		if num == prev + 1:
			prev = num
		else:
			if start == prev:
				result.append(f"{start}")
			elif prev == start + 1:
				result.append(f"{start},{prev}")
			else:
				result.append(f"{start}-{prev}")
			start = num
			prev = num

	# Handle the last sequence
	if start == prev:
		result.append(f"{start}")
	elif prev == start + 1:
		result.append(f"{start},{prev}")
	else:
		result.append(f"{start}-{prev}")

	return ",".join(result)


def cosine_similarity(vector_a, vector_b):

	'''
	cosine similarity 

	'''

	return np.dot(vector_a, vector_b)/(np.linalg.norm(vector_a)*np.linalg.norm(vector_b))



def connected_component_mask(
	mask, 
	structure=None,
	largest_component_only=False
):

	'''
	connected component mask

	'''

	# get connected components
	labels, _= label(
		mask, 
		structure=structure
	)

	# only keep largest component
	if largest_component_only:

		largest_component_id, largest_component_size = -1, -1
		for i in range(1, labels.max()+1):
			component_size = np.sum(labels == i)
			if component_size > largest_component_size:
				largest_component_id = i
				largest_component_size = component_size
	

		connected_components_mask = (labels == largest_component_id)
		
	else:

		# mask all components

		connected_components_mask = (labels > 0)

	return connected_components_mask


def distance_from_point_to_line_segment(x, y, x1, y1, x2, y2):

	'''
	Calculate the shortest distance between a point (x, y) and a line segment defined by points (x1, y1) and (x2, y2).
	
	'''

	# Function to calculate squared distance between two points
	def distance_squared(x1, y1, x2, y2):
		return (x2 - x1)**2 + (y2 - y1)**2

	# Calculate the squared distance between the point and both endpoints of the segment
	segment_length_squared = distance_squared(x1, y1, x2, y2)
	if segment_length_squared == 0:
		return math.sqrt(distance_squared(x, y, x1, y1))

	# Calculate the parameter t for the closest point on the line segment to the point (x, y)
	t = max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / segment_length_squared))

	# Calculate the coordinates of the closest point on the line segment
	closest_point_x = x1 + t * (x2 - x1)
	closest_point_y = y1 + t * (y2 - y1)

	# Calculate the distance between the point and the closest point on the line segment
	distance = math.sqrt(distance_squared(x, y, closest_point_x, closest_point_y))

	return distance

def line_segment_intersection(line1, line2):

	'''
	finds intersection of two line segments

	'''

	x1, y1 = line1[0]
	x2, y2 = line1[1]
	x3, y3 = line2[0]
	x4, y4 = line2[1]

	denominator = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)

	# Check if lines are parallel
	if denominator == 0:
		return None  # Lines are parallel

	# Calculate intersection point
	intersection_x = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denominator
	intersection_y = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denominator

	return intersection_x, intersection_y



def ccw(A,B,C):

	'''
	function to help with whether two lines segments intersect

	'''

	return (C[1]-A[1]) * (B[0]-A[0]) > (B[1]-A[1]) * (C[0]-A[0])

def load_stack(path):

	'''
	loads in a stack array

	'''

	# read in data
	stack_array = io.imread(path)

	return stack_array


def normalize_timepoint_filenames(path):

	'''
	renames zero padded timepoint files (e.g. t01.tif, t001.tif)
	to t1.tif so they match the names used when saving.
	existing files are never overwritten

	'''

	for file_name in listdir(path):
		match = re.match(r"^t(\d+)\.tif$", file_name)
		if match is None:
			continue
		normalized_name = f't{int(match.group(1))}.tif'
		if normalized_name == file_name:
			continue
		if normalized_name in listdir(path):
			continue
		rename(join(path, file_name), join(path, normalized_name))


def invalid_cell_id_timepoints(instance_segmentation):

	'''
	gets timepoints that have cell ids that cannot be stored as
	16-bit (ids must be whole numbers from 0 to MAX_CELL_ID)

	'''

	return [
		idx + 1 for idx, image in enumerate(instance_segmentation)
		if image.min() < 0 or image.max() > MAX_CELL_ID or np.any(image % 1 != 0)
	]


def load_stack_from_timepoints(
	path, 
	num_timepoints,
	img_shape,
	progress_bar=None, 
	progress_bar_msg='Load Stack'
):

	'''
	loads in a stack array

		- returns errors for any timepoints that are missing or dont match the raw data, in
		  which case the stack should not be used because those timepoints are empty

	'''

	# rename files that start with "frame"
	# to make compatible with old versions
	frame_filenames = [x for x in listdir(path) if x.startswith('frame_')]
	for frame_filename in frame_filenames:

		# get id 
		timepoint_id = frame_filename[:-4].split('_')[1]

		old_name = join(path, frame_filename)
		new_name = join(path, f't{timepoint_id}.tif')
		rename(old_name,  new_name)

	# normalize zero padded names (e.g. t01.tif) to t1.tif
	normalize_timepoint_filenames(path)

	# get only filenames that are t followed by integer of type .tif
	file_names = [x for x in listdir(path) if re.match(r"^t\d+\.tif$", x)]

	# need to sort by integer timepoint ids
	timepoint_ids = [int(file_name[:-4][1:]) for file_name in file_names]
	sorted_file_names = [x for _, x in sorted(zip(timepoint_ids, file_names))]
	sorted_timepoint_ids = sorted(timepoint_ids)
	all_timepoint_ids = [idx+1 for idx in range(num_timepoints)]

	# set up progress bar
	if progress_bar is not None:
		progress_bar.prepare(
			min_val=0,
			max_val=len(sorted_file_names)+1,
			process=progress_bar_msg
		)

	stack = []
	missing_timepoint_ids = []
	mismatched_shapes = {}
	for timepoint_id in all_timepoint_ids:

		# file exists for timepoint
		if timepoint_id in sorted_timepoint_ids:

			file_name = sorted_file_names[sorted_timepoint_ids.index(timepoint_id)]

			if progress_bar is not None:
				progress_bar.set_value(timepoint_id-1)
				progress_bar.set_text(f'{progress_bar_msg} - Timepoint {timepoint_id}/{num_timepoints}')

			image = io.imread(join(path, file_name))

			# make sure same shape
			if img_shape != image.shape:
				mismatched_shapes.setdefault(image.shape, []).append(timepoint_id)
				image = np.zeros(img_shape)

		
		# file doesn't exist - create empty
		else:
			image = np.zeros(img_shape)
			missing_timepoint_ids.append(timepoint_id)


		# read in data
		stack.append(image)

	if progress_bar is not None:
		progress_bar.reset()

	# compile errors
	errors = []
	if len(missing_timepoint_ids) > 0:
		errors.append(f'Missing files for timepoints {missing_timepoint_ids}')
	for shape, timepoint_ids in mismatched_shapes.items():
		errors.append(f'Shape {shape} for timepoints {timepoint_ids}')

	return np.array(stack), errors


def atan_radians_to_angle(angle_radians, angle_range, angle_units):

	'''
	given atan return type (radians in range -pi/2 to pi/2), convert to correct range and units
	'''

	# convert to correct range
	if angle_range == '0 to 90':
		angle_radians = abs(angle_radians)
	elif angle_range == '-90 to 90':
		pass
	elif angle_range == '0 to 180':
		if angle_radians < 0:
			angle_radians = math.pi + angle_radians

	# convert to correct units
	if angle_units == 'radians':
		return angle_radians

	if angle_units == 'degrees':
		return angle_radians * (180 / math.pi)
	

def convert_angle_for_configs(angle_degrees, angle_range, angle_units):

	'''
	given an angle in degrees in any range, convert to configs range and units
	
	'''

	# convert to correct range
	if angle_range == '0 to 90':
		# reflect across y
		if angle_degrees > 90:
			angle_degrees = 180 - angle_degrees
		# reflect across x
		elif -90 <= angle_degrees < 0:
			angle_degrees = -1*angle_degrees
		# reflect across y=x
		elif -180 <= angle_degrees < -90:
			angle_degrees += 180
	
	elif angle_range == '-90 to 90':
		# reflect across y=-x
		if angle_degrees > 90:
			angle_degrees -= 180
		# reflect across y=x
		if angle_degrees < -90:
			angle_degrees += 180

	elif angle_range == '0 to 180':
		# reflect across y=x or y=-x
		if angle_degrees < 0:
			angle_degrees += 180

	# convert to correct units
	if angle_units == 'degrees':
		return angle_degrees

	if angle_units == 'radians':
		return angle_degrees * (math.pi / 180)


def slope_to_angle(slope, angle_range, angle_units):

	'''
	given a slope returns the angle 

		- assumes that slope is given in standard x,y coordinate
		  system where positive y goes in the up direction

	'''

	# arctans returns value in radians 
	# between -pi/2 and pi/2
	angle_radians = math.atan(slope)

	# convert to correct range and units
	return atan_radians_to_angle(angle_radians, angle_range, angle_units)


def angle(x1, y1, x2, y2, angle_range='-90 to 90', angle_units='degrees'):

	'''
	finds the angle between two points
	
	'''

	if x1 == x2:
		angle_radians = math.pi/2

	else:
		# get slope
		slope = (y2-y1) / (x2-x1)

		# get angle in radians
		angle_radians = math.atan(slope)

	# convert to correct range and units
	return atan_radians_to_angle(angle_radians, angle_range, angle_units)


def round_metric(value, num_digits=5):

	'''
	rounds metric value to 5 decimals, but small values keep
	5 significant digits so they dont round to 0

	'''

	# floating point error of a value that is really 0
	if abs(value) < 1e-12:
		return np.round(value, num_digits)

	# use more decimals for small values
	num_decimals = num_digits
	if abs(value) < 1:
		num_decimals = max(num_digits, num_digits - 1 - math.floor(math.log10(abs(value))))

	return np.round(value, num_decimals)


def euclidean_distance(x1, y1, x2, y2, xy_res):

    return math.sqrt((xy_res*(x2-x1))**2 + (xy_res*(y2-y1))**2)


def node_distances(node_positions, xy_res=1):

	'''
	From a list of nodes, find the maximum distance between any two and the angle of that line
	'''
	
	# all combinations of two nodes
	combinations = itertools.combinations(node_positions, 2)

	max_distance = -1
	max_node_pair = []
	# iterate through combinations
	for combination in combinations:
		centroid1, centroid2 = combination
		# calc distance between two nodes
		distance = euclidean_distance(centroid1[0], centroid1[1], centroid2[0], centroid2[1], xy_res)
		# save length and node if max distance so far
		if distance > max_distance: 
			max_distance = distance
			max_node_pair = [centroid1, centroid2]

	return max_distance, max_node_pair


def rotate_axis(angle, vertices):
    
    """
    rotates axis clockwise (backwards)

    """

    rotation_matrix = np.array([[math.cos(angle), -math.sin(angle)],
                               [math.sin(angle), math.cos(angle)]])

    inv_rot_mat = np.linalg.inv(rotation_matrix)
    translated_points = np.zeros(shape = (len(vertices), 2))

    for vertex_index, vertex in enumerate(vertices):
        vector = np.array(vertex)
        translated_pt = np.matmul(inv_rot_mat, vector)
        translated_points[vertex_index, :] = translated_pt

    return translated_points


def max_vertical_distance(centroid, vertices):

    """
    find the maximum vertical distance across a polygon. 
    
    	- equivalent of finding the max height of any vertex above the other parts of the polygon


    """

    if type(vertices) != np.ndarray:
        vertices = np.array(vertices)

	# get vertices in clockwise order
    clockwise_vertices = clockwise(centroid, vertices)

	# make array of each vertex pair (line) in clockwise order
	# starting from last vertex
    lines = [[clockwise_vertices[-1], clockwise_vertices[0]]]    
    for vertex_index in range(len(clockwise_vertices)-1):
        lines.append([clockwise_vertices[vertex_index], clockwise_vertices[vertex_index+1]])
    lines = np.array(lines)
		
    potential_maximums = []                                                                      
	# iterate through cell vertices
    for vertex in vertices:
		# iterate through polygon lines (edges)
        for line in lines:
			# sort x values for each pair of vertices
            sorted_x_values = sorted([line[0,0], line[1,0]])
			# check that current vertex x-coord is between x-coords of edge (vertex pair)
            if vertex[0] >= sorted_x_values[0] and vertex[0] <= sorted_x_values[1]:
				# check that current vertex is not part of line
                if not any([all(corner == vertex) for corner in line]):
					# check that vertices aren't lined up vertically (same x-coords)
                    if (line[0,0] - line[1,0]) != 0:     
						# get equation of line (edge)               
                        line_slope = (line[0,1] - line[1,1])/(line[0,0] - line[1,0])
                        y_intercept = line[0,1] - line_slope*line[0,0]
						# get value of current vertex x-coord on line
                        y_value_of_vertical_intercept = line_slope*vertex[0]+y_intercept
						# append distance between current vertex y-coord and its y-coord on the line 
                        potential_maximums.append(abs(vertex[1]-y_value_of_vertical_intercept)+1)

    for line in lines: 
		# if vertical edge
        if (line[0,0] - line[1,0]) == 0:
			# append height of edge
            potential_maximums.append(abs(line[0,1] - line[1,1])+1)

    return max(potential_maximums)


def shoelace_area(vertices):
    
	"""
	computes area of polygon using shoelace method

		- vertices: nx2 array of vertex coordinates

	"""

	# if no vertices then return nan
	if len(vertices) == 0:
		return np.nan

	area = (vertices[-1][0]*vertices[0][1] - vertices[0][0]*vertices[-1][1])

	for index in range(len(vertices)-1):

		area += (vertices[index][0]*vertices[index+1][1] - vertices[index+1][0]*vertices[index][1])

	return abs(0.5*area)


def loops_area(loops):

	"""
	computes area enclosed by closed loops of vertices

		- loops: list of loops, where each loop is an ordered list of vertex coordinates
		- areas of separate loops are added and areas of holes are subtracted

	"""

	area = 0
	for idx, loop in enumerate(loops):

		# loop is a hole if it is inside of an odd number of other loops
		num_outer_loops = sum([
			geometry.Polygon(other_loop).contains(geometry.Point(loop[0]))
			for other_idx, other_loop in enumerate(loops) if other_idx != idx and len(other_loop) >= 3
		])

		area += shoelace_area(loop) if num_outer_loops % 2 == 0 else -shoelace_area(loop)

	return area


def align_time_series(values, time_values, method):

	'''
	align time series
	
	'''


	# if value is nan
	if np.isscalar(values) and np.isnan(values):
		return values, time_values

	# convert to numpy array
	values = np.array(values, float)
	time_values = np.array(time_values, float)
	n = len(time_values)

	# if all nan then return original
	valid_mask = np.isfinite(values)
	if np.all(~valid_mask):
		return values, time_values

	# get valid indices
	valid_indices = np.where(valid_mask)[0]


	# alignment method
	if method == 'appearance':

		# get minimum
		first_valid_idx = np.min(valid_indices)

		# exclude boundaries
		if exclude_boundaries and first_valid_idx == 0:
			return np.full(n, np.nan), np.full(n, np.nan)


		# shift
		values = values[first_valid_idx:]
		time_values = time_values[first_valid_idx:] - time_values[first_valid_idx]

		# pad data and time values
		time_values = pad_1d_with_nans(time_values, target_size=n, pad_position='end')
		values = pad_1d_with_nans(values, target_size=n, pad_position='end')
	
	elif method == 'disappearance':

		# get maximum
		last_valid_idx = np.max(valid_indices)

		# exclude boundaries
		if exclude_boundaries and last_valid_idx == n-1:
			return np.full(n, np.nan), np.full(n, np.nan)

		# shift time values
		values = values[:last_valid_idx+1]
		time_values = time_values[:last_valid_idx + 1] - time_values[last_valid_idx]

		# pad
		time_values = pad_1d_with_nans(time_values, target_size=n, pad_position='start')
		values = pad_1d_with_nans(values, target_size=n, pad_position='start')


	return values, time_values



def pad_1d_with_nans(arr, target_size, pad_position='end'):

	'''
	pad with nans

	'''

	# convert to numpy array
	arr = np.asarray(arr, dtype=float)  # ensure float so NaNs are allowed
	
	# size of current array
	current_size = len(arr)

	# if long enough ignore
	if current_size >= target_size:
		return arr  

	# get amount to pad and create padding
	n_pad = target_size - current_size
	padding = np.full(n_pad, np.nan)

	if pad_position == 'end':
		return np.concatenate([arr, padding])
	elif pad_position == 'start':
		return np.concatenate([padding, arr])
	else:
		return None


def cumulative_time_series(values):

	'''
	cumulative time series

	'''


	# if value is nan
	if np.isscalar(values) and np.isnan(values):
		return np.nan

	# convert to numpy array
	values = np.array(values, float)


	# compute cumulative sum ignoring NaNs
	csum = np.nancumsum(values)

	return csum



def normalize_time_series_by_first_valid_timepoint(values, exclude_if_no_data_in_first_timepoint=False):

	'''
	normalize by first non nan timepoint

	'''


	# if value is nan
	if np.isscalar(values) and np.isnan(values):
		return np.nan

	# convert to numpy array
	values = np.array(values, float)

	# if all nan then return values
	valid_mask = np.isfinite(values)
	if np.all(~valid_mask):
		return values

	# get valid indices
	valid_indices = np.where(valid_mask)[0]

	# get minimum
	first_valid_idx = np.min(valid_indices)

	# exclude if on data in first timepoint
	if exclude_if_no_data_in_first_timepoint and first_valid_idx != 0:
		return np.full(len(values), np.nan)

	# normalize values
	normalized_values = values / values[first_valid_idx]


	return normalized_values

def central_difference_rate_of_change(values, times):

	'''
	computes central difference rate of change for 1d lists
		- ignores nans
	
	'''

	# if value is nan
	if np.isscalar(values) and np.isnan(values):
		return np.nan

	values = np.array(values, dtype=np.float64)
	times = np.array(times, dtype=np.float64)

	# Initialize output with NaNs
	rates = np.full(values.shape, np.nan)

	# Identify non-NaN indices
	mask = np.isfinite(values)
	idx = np.where(mask)[0]

	if len(idx) < 3:
		return rates # Not enough points to compute a central difference

	# Extract valid data points
	v_valid = values[idx]
	t_valid = times[idx]

	# Vectorized central difference: (Value_after - Value_before) / (Time_after - Time_before)
	# This aligns the "next" and "previous" points relative to every "middle" point
	delta_v = v_valid[2:] - v_valid[:-2]
	delta_t = t_valid[2:] - t_valid[:-2]

	# Compute rates for the valid 'middle' points
	# We avoid division by zero if times are identical
	valid_rates = np.divide(delta_v, delta_t, out=np.full_like(delta_v, np.nan), where=delta_t != 0)

	# Map the calculated rates back to their original positions
	# The first and last valid points remain NaN because they aren't 'central'
	rates[idx[1:-1]] = valid_rates

	return rates






def clockwise(centroid, vertices):

	"""
	orders vertices of polygon in clockwise order

		- cell must be convex

	"""
    
	if type(vertices) == np.ndarray:
		vertices = vertices.tolist()
	if type(centroid) == np.ndarray:
		centroid = centroid.tolist()
    
	angles_to_centroid = []
	angle_vertices = []

	for vertex in vertices:     
		if vertex[0] == centroid[0]:
			if vertex[1]< centroid[1]:
				angles_to_centroid.append(1.5*math.pi)
				angle_vertices.append(vertex)
			elif vertex[1] > centroid[1]:
				angles_to_centroid.append(math.pi/2)
				angle_vertices.append(vertex)
		else:
			angle = math.atan(abs((vertex[1]-centroid[1]))/abs((vertex[0]-centroid[0])))
			if vertex[0] > centroid[0] and vertex[1] >= centroid[1]:
				angles_to_centroid.append(angle)
				angle_vertices.append(vertex)
			elif vertex[0] < centroid[0] and vertex[1] >= centroid[1]:
				angles_to_centroid.append(math.pi - angle)
				angle_vertices.append(vertex)
			elif vertex[0] < centroid[0] and vertex[1] <= centroid[1]:
				angles_to_centroid.append(math.pi + angle)
				angle_vertices.append(vertex)
			elif vertex[0] > centroid[0] and vertex[1] <= centroid[1]:
				angles_to_centroid.append(2*math.pi - angle)
				angle_vertices.append(vertex)

	sorted_angles = sorted(angles_to_centroid)
	sorted_vertices = [angle_vertices[angles_to_centroid.index(angle)] for angle in sorted_angles]

	return sorted_vertices


def any_pixel_adjacent_to_timepoint_edge(coords, timepoint_width, timepoint_height):

	'''
	returns true if any coordinate in coordinates array
	is adjacent to timepoint edge

	'''

	x, y = coords[:,0], coords[:,1]

	x_edge = (x == 0).any() or (x == timepoint_width-1).any()
	y_edge = (y == 0).any() or (y == timepoint_height-1).any()

	is_any_pixel_adjacent = x_edge or y_edge 

	return is_any_pixel_adjacent


def circle_image(x, y, r, image_width, image_height):

	'''
	creates circle image

	'''

	# create empty image
	image = np.zeros((image_height, image_width), dtype=np.uint8)

	# get circle coordinates
	circle_coords = pixel_circle_coordinates(x, y, r, image_width, image_height)
	
	# set circle coordinate pixels
	image[circle_coords[:,1], circle_coords[:,0]] = 1

	return image


@jit(nopython=True)
def coords_from_image(image, value=True):

	'''
	returns n x 2 array of all coordinates from image with specified value

	'''

	y, x = np.where(image == value)

	coords = np.hstack((
		x.reshape(-1,1), 
		y.reshape(-1,1)
	))

	return coords


def coords_from_image_batch(image):

	'''
	get coords from image in batch

		- uses fast sparse matrix libraries

	'''

	cols = np.arange(image.size)

	m = csr_matrix((cols, (image.ravel(), cols)),
	                      shape=(int(image.max()) + 1, image.size))

	out_coords = [np.unravel_index(row.data, image.shape) for row in m]

	return out_coords


def distance(a, b, pixel_correction=False):

	'''
	return distance between coordinates
		- pixel correction adds 1 to both x and y difference

	'''

	x_diff = abs(a[0] - b[0])
	y_diff = abs(a[1] - b[1])

	if pixel_correction:
		x_diff += 1
		y_diff += 1

	return np.sqrt(x_diff**2 + y_diff**2)


def is_pixel_connected(a, b, connectivity=8):

	'''
	true if two pixels are connected

	'''

	#  if numpy arrays convert to tuple
	if isinstance(a, np.ndarray):
		a = tuple(a.tolist())

	if isinstance(b, np.ndarray):
		b = tuple(b.tolist())

	a_neighbors = connected_coords_array(a, connectivity=connectivity)
	a_neighbors_set = coordinates_array_to_set(a_neighbors)

	if b in a_neighbors_set:
		return True

	return False


def pixel_circle_coordinates(x, y, r, timepoint_width, timepoint_height, method='skimage'):

	'''
	computes pixel coordinates of circle around (x,y) within timepoint

	'''

	if method == 'skimage':
		y_coords, x_coords = skimage.draw.disk((y, x), r, shape=(timepoint_height, timepoint_width))

		circle_coords = np.hstack((
			x_coords.reshape(-1,1),
			y_coords.reshape(-1,1)
		))


	if method == 'custom':
		# create 2d arrays of all coords
		x_coords = np.arange(x - r, x + r + 1).reshape(-1, 1)
		y_coords = np.arange(y - r, y + r + 1).reshape(-1, 1)

		x_coords = np.tile(x_coords, 2*r + 1).transpose()
		y_coords = np.tile(y_coords, 2*r + 1)

		# compute distances and mask
		dist = np.sqrt((x_coords - x)**2 + (y_coords - y)**2)
		mask = dist <= r

		# get pixel coords
		x_coords, y_coords = x_coords[mask], y_coords[mask]

		# only keep valid coords
		in_timepoint_mask = (x_coords >= 0) & (y_coords >= 0) & (x_coords < timepoint_width) & (y_coords < timepoint_height)
		circle_coords = np.hstack((
			x_coords[in_timepoint_mask].reshape(-1,1),
			y_coords[in_timepoint_mask].reshape(-1,1) 
		))


	return circle_coords


def pixel_connectivity_structure_element(connectivity=4):

	'''
	returns structure elements for connected component analysis

	'''

	if connectivity == 4:

		structure = np.array([
				[0, 1, 0],
				[1, 1, 1],
				[0, 1, 0]
			]) 

	elif connectivity == 8:

		structure = np.ones((3,3))

	return structure


def slope(a, b, pixel_correction=False, flip_y=False):

	'''
	return slope between coordinates

	'''

	
	# compute change in coordinates	
	delta_x = a[0] - b[0]
	delta_y = a[1] - b[1]

	# flip y for conversion from image coordinates
	# to standard coordinates
	if flip_y:
		delta_y *= -1

	# return infinite slope
	# if x coordinates are the same
	if delta_x == 0:
		return np.inf

	# pixel correction if computing slope on pixels
	if pixel_correction:
		delta_x = (abs(delta_x) + 1) * np.sign(delta_x)
		delta_y = (abs(delta_y) + 1) * np.sign(delta_y)

	# compute slope
	slope = delta_y / delta_x

	return slope


def distance_vertex_slope(polygon_vertices, centroid, vertices_to_check, slope, xy_res=1):

	'''
	given polygon vertices and line slope, find intersection of longest line with slope starting at one vertex to other vertex/edge
	'''


	# clockwise vertices
	clockwise_vertices = clockwise(centroid, polygon_vertices)

	# create polygon
	polygon = geometry.Polygon(clockwise_vertices)

	# perp line vars
	dx = 10000 / np.sqrt(1+slope**2)
	dy = slope*dx
	
	# iterate through possible vertices
	max_distance = -1
	for vertex in vertices_to_check:

		# create perp line from vertices
		line = geometry.LineString([(vertex[0]-dx, vertex[1]-dy), (vertex[0]+dx, vertex[1]+dy)])

		# find line intersection with polygon
		intersection_line = polygon.intersection(line)

		# if finds <2 or >3 intersection pts, continue
		if intersection_line.is_empty or not isinstance(intersection_line, geometry.LineString):
			continue

		# get endpoints of line
		first = np.array(intersection_line.coords[0])
		last = np.array(intersection_line.coords[-1])

		# find length of line
		distance = euclidean_distance(first[0], first[1], last[0], last[1], xy_res)

		# keep if greatest distance so far
		if distance	> max_distance:
			max_distance = distance

	return max_distance


def connected_coords_array(coordinate, connectivity=8, timepoint_width=None, timepoint_height=None):

	'''
	coordinate: tuple that represents an (x, y) coordinate
	n_connectivity: how many adjacent pixels to consider connected

	if timepoint width and timepoint height are provided then will not include pixels out of timepoint

	'''

	coords_array = []

	coords_array.append((coordinate[0]-1, coordinate[1]))
	coords_array.append((coordinate[0], coordinate[1]-1))
	coords_array.append((coordinate[0], coordinate[1]+1))
	coords_array.append((coordinate[0]+1, coordinate[1]))
	

	# include diagonal pixels 
	if connectivity == 8:

		coords_array.append((coordinate[0]-1, coordinate[1]-1))
		coords_array.append((coordinate[0]-1, coordinate[1]+1))
		coords_array.append((coordinate[0]+1, coordinate[1]-1))
		coords_array.append((coordinate[0]+1, coordinate[1]+1))

	coords_array = np.array(coords_array)

	# remove coordinates out of timepoint
	if timepoint_width is not None and timepoint_height is not None:
		x_mask = (coords_array[:, 0] >= 0) & (coords_array[:, 0] < timepoint_width) 
		y_mask = (coords_array[:, 1] >= 0) & (coords_array[:, 1] < timepoint_height)
		in_timepoint_mask = x_mask & y_mask
		coords_array = coords_array[in_timepoint_mask]

	return coords_array

def coords_array_intersection(coords_a, coords_b):

	'''
	returns intersection between 2 coords arrays

	'''

	coords_a_set = coordinates_array_to_set(coords_a)
	coords_b_set = coordinates_array_to_set(coords_b)

	intersection = np.array(list(coords_a_set.intersection(coords_b_set)))

	return intersection


def coords_array_union(coords_a, coords_b):

	'''
	returns union of 2 coords arrays

	'''
	coords_a_set = coordinates_array_to_set(coords_a)
	coords_b_set = coordinates_array_to_set(coords_b)

	union = np.array(list(coords_a_set.union(coords_b_set)))

	return union


def coordinates_array_to_set(coordinates_array):

	'''
	take a n x 2 numpy array of coordinates and returns the 
	coordinates as a set of tuples

	'''

	x_coords, y_coords = coordinates_array[:,0], coordinates_array[:,1]
	coordinates_set = set(zip(x_coords, y_coords))

	return coordinates_set


def get_two_furthest_pixels(coords_a, coords_b=None):

	'''
	take a n x 2 numpy array of coordinates and return the 
	two furthest pixels from each other using euclidean distance

	return all possible options

	'''

	same_arrays = False

	if coords_b is None:
		coords_b = coords_a
		same_arrays = True

	# find all pairwise distances
	dist_matrix = spatial.distance_matrix(coords_a, coords_b)
	
	# zero out lower triangle to avoid duplicates if same array is used
	if same_arrays:
		dist_matrix = np.triu(dist_matrix)

	# find indices of all max values
	indices_a, indices_b = np.where(dist_matrix == dist_matrix.max())
	coords_a, coords_b = coords_a[indices_a], coords_b[indices_b]

	return coords_a, coords_b


def compute_border_coords(coords, timepoint_width, timepoint_height, connectivity):

	# create cell image mask
	cell_image = np.zeros(shape=(timepoint_height, timepoint_width))

	x, y = coords[:,0], coords[:,1]

	cell_image[y, x] = 1

	# get structuring kernel
	structure = pixel_connectivity_structure_element(
		connectivity
	)

	# erode image
	eroded_image = ndimage.binary_erosion(
		cell_image,
		structure=structure
	)

	# subtract to get border mask
	border_mask = (cell_image - eroded_image).astype(bool)

	# get border coords
	border_coords = coords_from_image(border_mask)


	return border_coords

def strided_windows(
	array, 
	stride,
	window_size, 
	padding_method
):
    
    '''
    creates windows of array using strides used for very fast
    vectorized operation on images
    
    '''
    
    # pad
    if padding_method == 'zeros':
        image = np.pad(array, window_size // 2)
    elif padding_method == 'mode':
        
        # for mode pad so that values are larger than max value
        # first pad with one higher than max
        image = np.pad(
        	array, 
        	window_size // 2, 
        	mode='constant', 
        	constant_values=array.max()+1
        )
       
        # replace those with increasing values from max
        num_border_elements = len(image[image == array.max()+1])
        border_elements = np.arange(array.max()+1, array.max()+1+num_border_elements)
        
        # set border elements
        image[image == array.max()+1] = -1
        
    # get shapes
    im_h, im_w = image.shape
    f_h, f_w = (window_size, window_size)

    out_shape = (1 + (im_h - f_h) // stride, 1 + (im_w - f_w) // stride, f_h, f_w)
    out_strides = (image.strides[0] * stride, image.strides[1] * stride, image.strides[0], image.strides[1])

    windows = as_strided(
        x=image,
        shape=out_shape,
        strides=out_strides
    )
    
    return windows 


def mode_filter_vectorized(
	windows
):

	'''
	mode filter using strides for very fast operation

	- deprioritize values are values that should not be prioritized
	  when there is a tie

	'''


	# get window size
	window_size = windows.shape[1]

	# reshape windows into 2d array
	windows = windows.reshape(-1, window_size*window_size)
	
	# get maximum value in array
	max_val = windows.max()

	# mask for pixels where entire window is -1 or 0
	# meaning this pixel is completely surrounded by  
	# background and other membrane pixels
	background_mask = (windows <= 0).all(axis=-1) 

	# mask for pixels where entire window is background pixels
	all_zero_mask = (windows == 0).all(axis=1)

	# dont want to include 0 or -1 in mode calculation
	# so disqualify all of these pixels by setting their
	# values to incremented integer larger than max
	disqualify_mask = (windows == -1) |  (windows == 0)
	windows[disqualify_mask] = np.arange(max_val + 1, max_val+ 1 + disqualify_mask.sum())

	# find modes
	modes = scipy.stats.mode(windows, axis=1, keepdims=False).mode

	# any mode where entire window was -1 or 0 set 
	# its modes to -1, to assign it to background
	modes[background_mask] = -1

	# any pixel that was surrounded by all membrane is set to a large value to 
	# disqualify it
	modes[all_zero_mask] = np.arange(max_val + 1, max_val + 1 + all_zero_mask.sum())

	return modes, max_val


@jit(nopython=True)
def mode_filter_iterative(windows):

	'''
	mode filter using iteration

	'''

	# create output array for modes
	modes = np.zeros(len(windows))

	# loop through every window
	# that needs to compute a mode
	for i in range(len(windows)):
	
		# get flattened window
		window = windows[i].flatten()
			
		# create array to keep track of counts
		counts = np.zeros(window.max()+1)

		# accumulate frequency counts
		for k in range(len(window)):	
			counts[window[k]] += 1
		
		# set mode to index with maximum
		modes[i] = counts.argmax()

	return modes

def unique_intensities_filter(array, window_size, mask=None):

	'''
	unique intensities filter vectorized

	'''


       
	# create windows using strides
	windows = strided_windows(
		array=array,
		stride=1,
		window_size=window_size,
		padding_method='zeros'
	)


	# set mask to whole image if none
	if mask is None:
		mask = np.ones_like(array).astype(bool)

	# apply mask
	windows = windows[mask]

	# mask for 4 pixel connectivity
	center_pixel_mask = np.array([
		[0,1,0], 
		[1,1,1], 
		[0,1,0]]
	).astype(bool)
	

	# reshape into 2d array
	windows = windows.reshape(-1, window_size*window_size)


	# get counts of each row vectorized
	counts = vectorized_unique(windows)

	# create output array
	unique_intensities_array = np.zeros(
		(array.shape[0], array.shape[1], counts.shape[1])
	)
	
	# set counts
	unique_intensities_array[mask] = counts

	return unique_intensities_array


def vectorized_unique(array):

	'''
	Compute bincount for each row of a 2D integer array, vectorized.
	Returns a 2D array where each row is the bincount of the corresponding input row.

	Parameters:
	array: 2D np.ndarray of shape (num_rows, num_cols), dtype=int and non-negative.

	Returns:
	counts: 2D np.ndarray of shape (num_rows, max_value+1) with counts per row.

	'''


	# get shape and max value
	# need to convert max to 64 bit int
	n_rows, n_cols = array.shape
	max_val =  np.int64(array.max())

	# create offsets per row to separate bins for each row
	offsets = np.arange(n_rows) * (max_val + 1)

	# flatten array with offsets
	flat = (array + offsets[:, None]).ravel()

	# total bins needed (each row has max_val+1 bins)
	minlength = n_rows * (max_val + 1)

	# bincount on flattened array
	bc = np.bincount(flat, minlength=minlength)

	# reshape back to (n_rows, max_val+1)
	counts = bc.reshape(n_rows, max_val + 1)

	return counts


def mask_border_labels(labeled):

	'''
	masks border labels with -1

	'''
    
	# get image shape
	image_height, image_width = labeled.shape

	# get unique labels touching each border 
	border_labels = np.unique(np.concatenate([
		labeled[0, :],     # top
		labeled[-1, :],    # bottom
		labeled[:, 0],     # left
		labeled[:, -1]     # right
	]))

	# exclude 0
	border_labels = border_labels[border_labels != 0]

	# create mask for all pixels with those labels
	mask = np.isin(labeled, border_labels)

	# copy and set to mask to -1
	output = labeled.copy()
	output[mask] = -1

	return output



def remove_small_components(labeled, min_component_size):

	'''
	removes small components from a labeled image

	'''

	# count the number of pixels in each label
	component_sizes = np.bincount(labeled.ravel())

	# create a mask for labels that meet the size threshold
	large_component_mask = component_sizes >= min_component_size

	# map each label to 0 if it's too small, otherwise keep it
	# for label=0 (background), always keep it (i.e., True at index 0)
	large_component_mask[0] = True

	# use the mask to zero out small components
	labeled_small_components_removed = labeled * large_component_mask[labeled]

	return labeled_small_components_removed



@jit(nopython=True)
def compute_border_mask(windows, labeled_image):

	'''
	computes border mask

		- optimized for numba
		- shape of windows is (height, width, window_size, window_size)

	'''

	# create boolean image to output
	border_mask = np.full(labeled_image.shape, False)

	# loop through windows
	for i in range(labeled_image.shape[0]):
		for j in range(labeled_image.shape[1]):

			# get 3x3 window centered at i,j pixel
			window = windows[i,j]

			# dont compute if center is zero        
			if not window[1,1]:
				continue

			# get bool window of whether window pixels match center pixel
			matching_center = (window == window[1,1])

			# if pixel is four connected by itself (left, right, up, down) it is not border
			four_connected = matching_center[0,1] and matching_center[1,0] and matching_center[1,2] and matching_center[2,1]
			if four_connected:
				continue
			
			# if pixel has at least one left, right, up or down AND at least one diff cell pixel in window
			# it is border
			four_connected_or = matching_center[0,1] or matching_center[1,0] or matching_center[1,2] or matching_center[2,1]
			if (~matching_center).sum() == 1 and four_connected_or:
				border_mask[i,j] = True
				continue

			# otherwise if at least one other same cell pixel in window
			# it is border
			# applies to diagonal connected cell pixels
			if (~matching_center).sum() <= 7:
				border_mask[i,j] = True

	return border_mask



def mean_filter(data, n=3):

	'''
	computes moving average of 1D signal

	'''

	# create moving average
	window_kernel = np.ones(n) / n

	# slide kernel across data
	smoothed_data = []
	for i in range(len(data)):

		# compute left and right index accounting for boundaries
		left_idx, right_idx = max(0, i - n//2), min(len(data)-1, i + n//2)

		# compute mean of data under window
		smoothed_value = np.mean(data[left_idx:right_idx+1])

		# store smoothed value
		smoothed_data.append(smoothed_value)

	return smoothed_data


def num_timepoints_to_interval_time(num_timepoints, t_res, time_units):

	'''
	converts number of timepoints to interval time

	'''

	# num time intervals is one less than number of timepoints
	num_time_intervals = num_timepoints-1

	# scale 
	if time_units == 'seconds':
		total_time = t_res * num_time_intervals
	elif time_units == 'minutes':
		total_time = t_res * num_time_intervals / 60
	elif time_units == 'hours':
		total_time = t_res * num_time_intervals / (60*60)
	elif time_units == 'days':
		total_time = t_res * num_time_intervals / (60*60*24)
	elif time_units == 'timepoints':
		total_time = num_time_intervals

	return total_time


def compute_total_time(timepoint_id_a, timepoint_id_b, t_res, time_units):

	'''
	computes total time for a timepoint interval
		- 1 timepoint interval range correspond to 0 dt

	'''

	# compute number of timepoints
	num_timepoints = timepoint_id_b - timepoint_id_a + 1
	num_time_intervals = num_timepoints - 1

	# scale 
	if time_units == 'seconds':
		total_time = t_res * num_time_intervals
	elif time_units == 'minutes':
		total_time = t_res * num_time_intervals / 60
	elif time_units == 'hours':
		total_time = t_res * num_time_intervals / (60*60)
	elif time_units == 'days':
		total_time = t_res * num_time_intervals / (60*60*24)
	elif time_units == 'timepoints':
		total_time = num_time_intervals

	return total_time


def time_series_axis_offset(timepoint_id, t_res, time_units):

	'''
	the value to subtract from a time series axis to put timepoint_id at 0

		- timepoint_ids_to_time_series_axis labels the first timepoint 1 in
		timepoint units but 0 in every other unit, while compute_total_time
		always returns elapsed intervals, so timepoint units need one more
		subtracted for the aligned timepoint to land on 0

	'''

	offset = compute_total_time(1, timepoint_id, t_res, time_units)

	if time_units == 'timepoints':
		offset += 1

	return offset


def convert_timepoints_to_units(timepoint_vals, t_res, time_units):

	'''
	computes total time from number of timepoints
		- 1 timepoint corresponds to 1 dt

	'''

	if time_units == 'timepoints':
		return timepoint_vals
	elif time_units == 'seconds':
		return timepoint_vals * t_res
	elif time_units == 'minutes':
		return timepoint_vals * (t_res / 60)
	elif time_units == 'hours':
		return timepoint_vals * (t_res / (60*60))
	elif time_units == 'days':
		return timepoint_vals * (t_res / (60*60*24))
