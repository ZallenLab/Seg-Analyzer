Metrics
=======

The ``Metrics Widget`` provides tools to generate plots and export metric data to CSV files.


GUI
---

Below is the graphical user interface for the ``Metrics Widget``.

.. image:: _static/metrics/gui.png
   :alt: metrics gui
   :width: 100%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Datasets Selector:** Specifies the datasets used to compute the selected metric. One or more loaded datasets can be selected.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Collections Selector:** Specifies the collections used to compute the selected metric. Only collections common to all datasets selected in the ``Datasets Selector`` can be selected.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Metric Type Selector:** Specifies the metric type. Metric types are described below.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Plot Type Selector:** Specifies the plot type. Plot types are described below.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Metric Selector:** Specifies the metric to be computed.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Time Selector:** Specifies the time range used to compute the metric (only available for per timepoint metrics, which includes tissue metrics).

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Display Plot Button:** Displays a plot of the selected metric.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Export Data Button:** Exports the metric data to a CSV file.


.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

Metric Types
------------

Two metric types are supported: ``per timepoint`` and ``per lifetime``. Each metric type has its own supported plot types and metric configurations, as described in the table below.

.. list-table::
    :widths: 1 2 1 2
    :header-rows: 1

    * - Metric Type
      - Description
      - Plot Types
      - Metric Configurations
    * - per timepoint
      - Measurements for which a value can be computed for a structure (cell, edge, or node) in every timepoint the structure is present.
      - - binned bar
        - correlation
        - distribution
        - time series
      - - exclude exterior structures
        - exclude incomplete node-edge structures
        - rate of change 
        - rate of change - time units 
        - rate of change - window size
    * - per lifetime
      - Measurements for which a single value can be computed for a structure (cell, edge, or node) for the entire lifetime of the structure.
      - - distribution
      - - complete tracks only
        - min timepoints
        - timepoint ID first
        - timepoint ID last
        - use data specs t0 and t_final

Cell Metrics
^^^^^^^^^^^^

.. list-table::
    :widths: 1 1 4 2
    :header-rows: 1
    :class: metric-table

    * - Metric Type
      - Metric Name
      - Description
      - Metric Configurations
    * - per timepoint
      - alignment index
      - Measures the similarity between the orientation of a cell and the orientations of its neighbors. Calculated based on cell ``long axis angle`` or cell ``long axis angle`` weighted by the cell ``aspect ratio``.

        .. raw:: html

           <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

        For a cell :math:`i` with long axis angle :math:`\theta_i` and adjacent cells :math:`j \in N(i)` with long axis angles :math:`\theta_j`, the alignment index is:

        .. math::
           AI_i = \frac{1}{|N(i)|} \sum_{j \in N(i)} \cos\left(2(\theta_j - \theta_i)\right)

        If ``aspect ratio weighting`` is enabled, each term is weighted by the aspect ratio weight of the adjacent cell, and the result is further weighted by the aspect ratio weight of cell :math:`i`:

        .. math::
           AI_i = w(AR_i) \cdot \frac{1}{|N(i)|} \sum_{j \in N(i)} \cos\left(2(\theta_j - \theta_i)\right) \, w(AR_j)

        where the aspect ratio weight is:

        .. math::
           w(AR) = \max\left(0,\ 1 - e^{\frac{\ln(0.01)}{\kappa - 1}(AR - 1)}\right)

        and :math:`\kappa` is the ``aspect ratio weighting factor``.
      - - aspect ratio weighting
        - aspect ratio weighting factor
    * -
      - area
      - Area of the cell. Computed based on the number of pixels for the instance segmentation, or the area of the polygon for the node-edge segmentation.
      - - length units
        - segmentation type
    * -
      - aspect ratio
      - Ratio of the cell ``long axis length`` to the cell ``short axis length``.
      - - segmentation type
    * -
      - average neighbor number of neighbors
      - Average ``number of neighbors`` of the cell’s neighbors.
      - - neighbors min adjacent pixels
        - segmentation type
    * -
      - centroid x
      - x-coordinate of the cell centroid. The centroid is computed as the mean position of all pixels in the cell’s instance segmentation.
      - - length units
        - reference axis
    * -
      - centroid y
      - y-coordinate of the cell centroid. The centroid is computed as the mean position of all pixels in the cell’s instance segmentation.
      - - length units
        - reference axis
    * -
      - long axis angle
      - Angle of the major axis of an ellipse fit to the cell boundary, relative to the reference axis.
      - - angle range
        - angle units
        - reference axis
        - segmentation type
    * -
      - long axis length
      - Length of the major axis of an ellipse fit to the cell boundary.
      - - length units
        - segmentation type
    * -
      - number of edges
      - Number of edges of the cell. Computed on the node-edge segmentation.
      -
    * -
      - number of neighbors
      - Number of neighboring cells. For the instance segmentation, the number of cells that contact the cell by at least ``neighbors min adjacent pixels`` number of pixels. For the node-edge segmentation, the number of cells that share an edge with the cell.
      - - neighbors min adjacent pixels
        - segmentation type
    * -
      - perimeter
      - Perimeter of the cell. Computed as the arc length of the contour defined by the border pixels for the instance segmentation, or as the sum of all edge lengths for the node-edge segmentation.
      - - length units
        - segmentation type
    * -
      - shape index
      - Ratio of the cell ``perimeter`` to the square root of the cell ``area``.
      - - segmentation type
    * -
      - short axis angle
      - Angle of the minor axis of an ellipse fit to the cell boundary, relative to the reference axis.
      - - angle range
        - angle units
        - reference axis
        - segmentation type
    * -
      - short axis length
      - Length of the minor axis of an ellipse fit to the cell boundary.
      - - length units
        - segmentation type
    * -
      - span
      - Length of the cell’s extent along the reference axis.
      - - length units
        - reference axis
        - segmentation type
    * -
      - span ratio
      - Ratio of the cell ``span`` parallel to the reference axis to the cell ``span`` perpendicular to the reference axis.
      - - reference axis
        - segmentation type
    * - per lifetime
      - always complete node-edge cell
      - Set to 1 if the cell’s node-edge segmentation is complete in every timepoint in which it is detected, otherwise set to 0. A cell is a complete node-edge cell if its node-edge segmentation has the same number of nodes and edges, and at least 3 of each (it forms a closed polygon).
      -
    * -
      - distance to line through reference point
      - Distance from the cell centroid to the line that passes through the reference point and is parallel to the reference axis.
      - - distance timepoint
        - length units
        - reference axis
        - reference point
    * -
      - distance to reference axis
      - Distance from the cell centroid to the line defined by the reference axis.
      - - distance timepoint
        - length units
        - reference axis - line
    * -
      - distance to reference point
      - Distance from the cell centroid to the reference point.
      - - distance timepoint
        - length units
        - reference point
    * -
      - lifetime
      - Total length of time that the cell is present.
      - - time units
    * -
      - never contacts image border
      - Set to 1 if the cell never touches the image border during the specified timepoint range, otherwise set to 0. Cells adjacent to background pixels still take the value 1.
      -
    * -
      - never contacts image border or background
      - Set to 1 if the cell is an interior cell in every timepoint in which it is detected, otherwise set to 0. A cell is an interior cell if its instance segmentation has no pixel adjacent to the background or the border of the image.
      -
    * -
      - time of appearance
      - The first timepoint a cell is detected.
      - - ignore divisions
        - ignore structures in first timepoint
        - interior cell criteria
        - time units
    * -
      - time of appearance from division
      - The first timepoint a cell is detected after a division.
      - - time units
    * -
      - time of disappearance
      - The last timepoint a cell is detected.
      - - ignore divisions
        - ignore structures in last timepoint
        - interior cell criteria
        - time units
    * -
      - time of division
      - The last timepoint a cell is detected before a division.
      - - time units
    * -
      - track angle
      - Angle of the cell track displacement vector relative to the reference axis.
      - - angle range
        - angle units
        - reference axis
    * -
      - track displacement
      - Magnitude of the cell track displacement vector, projected onto the reference axis.
      - - length units
        - reference axis - projection
    * -
      - track distance
      - Total distance traveled by the cell between specified timepoints. Calculated as the sum of the distances between the cell centroids in consecutive timepoints.
      - - length units
    * -
      - track extension velocity
      - Rate of change of the distance between the cell centroid and the reference axis within a specified time window. Positive values indicate movement away from the reference axis and negative values indicate movement toward it.
      - - length units
        - reference axis
        - reference point
        - use reference point
        - time units
    * -
      - track speed
      - The cell ``track distance`` divided by the time in a specified time window.
      - - length units
        - time units
    * -
      - track straightness
      - Ratio of the ``track displacement`` to the ``track distance``.
      -
    * -
      - track velocity
      - Magnitude of the track displacement vector projected onto the reference axis, divided by the time in a specified time window.
      - - length units
        - reference axis - projection
        - time units

Edge Metrics
^^^^^^^^^^^^

.. list-table::
    :widths: 1 1 4 2
    :header-rows: 1
    :class: metric-table

    * - Metric Type
      - Metric Name
      - Description
      - Metric Configurations
    * - per timepoint
      - angle
      - Angle of the edge relative to the reference axis.
      - - angle range
        - angle units
        - reference axis
    * -
      - centroid x
      - x-coordinate of the edge midpoint.
      - - length units
    * -
      - centroid y
      - y-coordinate of the edge midpoint.
      - - length units
    * -
      - length
      - Length of the edge.
      - - length units
    * - per lifetime
      - lifetime
      - Total length of time that the edge is present.
      - - time units
    * -
      - time of appearance
      - Timepoint in which the edge is first detected.
      - - ignore structures in first timepoint
        - time units
    * -
      - time of disappearance
      - Timepoint in which the edge is last detected.
      - - ignore structures in last timepoint
        - time units

Node Metrics
^^^^^^^^^^^^

.. list-table::
    :widths: 1 1 4 2
    :header-rows: 1
    :class: metric-table

    * - Metric Type
      - Metric Name
      - Description
      - Metric Configurations
    * - per timepoint
      - centroid x
      - x-coordinate of the node.
      - - length units
    * -
      - centroid y
      - y-coordinate of the node.
      - - length units
    * -
      - node order
      - Number of edges incident to the node.
      -
    * - per lifetime
      - lifetime
      - Total length of time that the node is present.
      - - time units
    * -
      - time of appearance
      - Timepoint in which the node is first detected.
      - - ignore structures in first timepoint
        - time units
    * -
      - time of disappearance
      - Timepoint in which the node is last detected.
      - - ignore structures in last timepoint
        - time units



Tissue Metrics
^^^^^^^^^^^^^^

Tissue metrics are computed for an entire collection at each timepoint and can only be displayed as ``time series`` plots.

.. list-table::
    :widths: 1 1 2 5 2
    :header-rows: 1
    :class: longtable

    * - Metric Type
      - Collection Type
      - Metric Name
      - Description
      - Metric Configurations
    * - per timepoint
      - cell
      - area
      - Total area of all cells.
      - - length units
    * -
      -
      - cluster area
      - Area of each cluster, calculated as the sum of areas of its cells. Clusters are computed using connected components and must contain at least ``min cells per cluster`` cells.
      - - cluster pixel connectivity
        - length units
        - min cells per cluster
    * -
      -
      - mitotic index
      - Number of dividing cells divided by the ``number of cells`` at each timepoint. A division is counted at the last timepoint the dividing cell is present.
      -
    * -
      -
      - number of cells
      - Number of cells.
      -
    * -
      -
      - number of clusters
      - Number of clusters. Clusters are computed using connected components and must contain at least ``min cells per cluster`` cells.
      - - cluster pixel connectivity
        - min cells per cluster
    * -
      -
      - number of divisions
      - Number of dividing cells at each timepoint. A division is counted at the last timepoint the dividing cell is present.
      -
    * -
      -
      - tissue length
      - Computes the tissue length relative to the reference axis. Can be calculated as the single longest line or the average of a user-specified number of equally spaced lines, and as the absolute length of or number of cells along each line.
      - - length units
        - reference axis
        - tissue length measurement
        - tissue length number of lines
    * -
      -
      - tissue span
      - Length of the tissue’s extent along the reference axis.
      - - length units
        - reference axis
    * -
      -
      - tissue span ratio
      - Ratio of the ``tissue span`` parallel to the reference axis to the ``tissue span`` perpendicular to the reference axis.
      - - reference axis
    * -
      - edge
      - number of edges
      - Number of edges.
      -
    * -
      - node
      - number of nodes
      - Number of nodes.
      -


.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->




Plot Types
----------

Four plot types are supported: ``binned bar``, ``correlation``, ``distribution``, and ``time series``. Each plot type has its own supported plot configurations, as described below.


Binned Bar
^^^^^^^^^^

Binned bar plots display one metric as binned values on the x-axis and another metric as an aggregated measurement (e.g., mean or sum) on the y-axis.


.. list-table::
    :widths: 3 7
    :header-rows: 1
    :width: 100%

    * - Binned Bar Plot Configuration
      - Description
    * - aggregate function
      - Aggregate function applied (e.g., mean, median).
    * - alpha
      - Transparency of displayed colors (0.0 = fully transparent, 1.0 = fully opaque).
    * - binned bar plot bin max
      - Maximum value for the rightmost bin.
    * - binned bar plot bin min
      - Minimum value for the leftmost bin.
    * - binned bar plot num bins
      - Number of bins.
    * - error bars
      - Error bars displayed (none, standard deviation, standard error).
    * - fill
      - If true, fills bars with color.
    * - legend
      - If true, displays the legend. 
    * - pool across datasets
      - If true, pools collections with the same name across datasets.


Correlation
^^^^^^^^^^^

Correlation plots display one metric on the x-axis and the other on the y-axis as a scatter plot.

.. list-table::
    :widths: 3 7
    :header-rows: 1
    :width: 100%

    * - Correlation Plot Configuration
      - Description
    * - display correlation
      - Correlation value displayed (none, correlation coefficient, coefficient of determination).
    * - legend
      - If true, displays the legend. 
    * - marker - correlation
      - Data point marker (o, x).
    * - pool across datasets
      - If true, pools collections with the same name across datasets.


Distribution
^^^^^^^^^^^^


Distribution plots display the distribution of values for a metric. Several graph types are available, including histograms, box plots, violin plots, and polar plots.


.. list-table::
    :widths: 3 7
    :header-rows: 1

    * - Distribution Plot Configuration
      - Description
    * - alpha
      - Transparency of displayed colors (0.0 = fully transparent, 1.0 = fully opaque).
    * - box plot display outliers
      - If true, displays outliers on box plots.
    * - box plot notch
      - If true, displays a notched box plot.
    * - box plot orientation
      - Orientation of the box and violin plots (horizontal or vertical).
    * - fill
      - If true, fills histogram bars, box plots and violin plots with color.
    * - histogram bins - bin range type
      - If default, then uses the default bins. If custom, then uses the histogram bins - min and histogram bins - max to determine the bins.
    * - histogram bins - max
      - Maximum value of largest histogram bin.
    * - histogram bins - min
      - Minimum value of smallest histogram bin.
    * - histogram bins - count
      - Number of bins for histograms and polar plots.
    * - legend
      - If true, displays the legend.
    * - normalize histogram
      - If true, normalizes the histogram to display percentages, otherwise displays frequencies.
    * - polar plot angle range
      - Angle range for polar plots (e.g., 0 to 90, -90 to 90, 0 to 180).
    * - polar plot angle units
      - Units for angles in polar plots (degrees or radians).
    * - pool across datasets
      - If true, pools collections with the same name across datasets.
    * - stack histogram
      - If true, stacks histogram bars for multiple datasets or collections.

Time Series
^^^^^^^^^^^

Time series plots display how a metric changes over time for one or more structures or collections. The x-axis represents timepoints and the y-axis represents the metric value, making it possible to track trends, dynamics, or temporal patterns. Aggregation options can combine multiple structures at each timepoint for summary statistics.



.. list-table::
    :widths: 3 7
    :header-rows: 1

    * - Time Series Plot Configuration
      - Description
    * - aggregate
      - If true, applies the aggregate function to the selected metrics.
    * - aggregate function
      - Aggregate function used to combine measurements (e.g., mean, median).
    * - alignment - exclude divisions
      - When aligning a cell by time of appearance or disappearance, excludes cells that appear/disappear as a result of a division. Only divisions marked with a divide forced track are counted; tracking does not detect divisions on its own (see :doc:`tracking`).
    * - error bars
      - Error bars (none, standard deviation, standard error).
    * - legend
      - If true, displays the legend. 
    * - marker - time series
      - Data point marker (none, o, x).
    * - normalize by first timepoint
      - Divides each metric value by the value at the first timepoint in the series.
    * - normalize by first timepoint - exclude if no data in first timepoint
      - If true, excludes data that has no valid value in the first timepoint.


**Alignment:** Time series plots support several alignment modes, which shift the time axis for one or more datasets for temporal registration.

.. list-table::
    :widths: 2 6 3
    :header-rows: 1

    * - Alignment Type
      - Description
      - Metric Types
    * - none
      - No alignment is applied.
      - - per timepoint
    * - appearance
      - Each structure is aligned to its first timepoint. Structures present at the start of the analyzed timepoint range are excluded. When the ``alignment - exclude divisions`` plot configuration is enabled, cells that arise from division are excluded.
      - - per timepoint
    * - disappearance
      - Each structure is aligned to its last timepoint. Structures present at the end of the analyzed timepoint range are excluded. When the ``alignment - exclude divisions`` plot configuration is enabled, cells that divide are excluded.
      - - per timepoint
    * - t0
      - Plots are aligned to the t0 set in the ``data specs`` category of the ``Dataset Configurations Widget``. The time axis is shifted so that timepoints before t0 are negative and timepoints after t0 are positive.
      - - per timepoint

Metric Configurations
---------------------

Metric configurations can be modified by clicking the ``Metric Configurations`` button next to the ``Metric Selector``.

.. image:: _static/metrics/metric_configurations.png
   :alt: metric configurations
   :width: 50%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

.. raw:: latex

   \clearpage\begingroup\small

.. list-table::
    :widths: 2 8
    :header-rows: 1

    * - Configuration Name
      - Description
    * - angle range
      - Range of angle values used to output metrics, specified in degrees (0 to 90, 0 to 180, -90 to 90).
    * - angle units
      - Units for angle measurements.
    * - aspect ratio weighting
      - Enables use of a weighting factor (:math:`\kappa`) to adjust the alignment index equation for cell aspect ratio (see ``alignment index`` above).
    * - aspect ratio weighting factor
      - Factor (:math:`\kappa`) that corresponds to the aspect ratio that yields a weighting of 0.99 and is exponentially scaled to 0 at an aspect ratio of 1.
    * - cluster pixel connectivity
      - Pixel connectivity to use when computing clusters (4 or 8).
    * - complete tracks only
      - Only computes metric for structures present for entire specified timepoint range.
    * - distance timepoint
      - Timepoint at which distance metrics are computed: ``t0`` or ``tfinal`` of the specified timepoint range (cells not present at that timepoint are excluded), or ``cell first`` or ``cell last``, the first or last timepoint the cell exists within the range.
    * - exclude exterior structures
      - If true, excludes cells that contact the image border or background pixels (for cell measurements), and excludes edges and nodes that contact at least one cell that contacts the image border or background pixels (for edge and node measurements).
    * - exclude incomplete node-edge structures
      - If true, excludes cells with incomplete node-edge segmentation, and excludes edges and nodes that contact cells with incomplete node-edge segmentation.
    * - ignore divisions
      - For time of appearance and disappearance, excludes cells that appear or disappear due to cell division. Only divisions marked with a divide forced track are counted; tracking does not detect divisions on its own (see :doc:`tracking`).
    * - ignore structures in first timepoint
      - If true, excludes structures that exist in the first timepoint.
    * - ignore structures in last timepoint
      - If true, excludes structures that exist in the last timepoint.
    * - interior cell criteria
      - For time of appearance and disappearance, number of consecutive timepoints a cell must not contact the image border or background pixels immediately after appearance or immediately before disappearance to be counted.
    * - length units
      - Units for length measurements (microns or pixels).
    * - min cells per cluster
      - Minimum number of cells in a group to be considered a cluster. Groups are identified by connected-component labeling: cells are grouped together if they are touching, based on the ``cluster pixel connectivity`` configuration.
    * - min timepoints
      - Minimum number of timepoints a structure must be present for the measurement to be computed.
    * - neighbors min adjacent pixels
      - Minimum number of adjacent pixels required for a cell to be considered a neighbor. Only used for metrics computed on the instance segmentation.
    * - rate of change
      - If true, computes the central difference rate of change.
    * - rate of change - time units
      - Time units used when computing rate of change.
    * - rate of change - window size
      - Time window size used to compute the rate of change.
    * - reference axis
      - Angle metrics are measured relative to this axis; span metrics are projected along this axis.
    * - reference axis - line
      - Reference axis whose infinite line is used for ``distance to reference axis``. If none is chosen, the metric is NaN.
    * - reference axis - projection
      - Axis to compute projection for metrics that compute vector magnitudes. If none is chosen, the original vector magnitude is used.
    * - reference point
      - Reference point used to compute distances.
    * - segmentation type
      - Segmentation type used to compute the metric (instance or node-edge).
    * - time units
      - Units for time measurements (timepoints, seconds, minutes, hours, days).
    * - timepoint ID first
      - First timepoint used to compute the metric.
    * - timepoint ID last
      - Last timepoint used to compute the metric.
    * - tissue length measurement
      - Measurement returned for ``tissue length``. Either the length of the line, or the number of cells the line passes through, measured on the widest line or averaged over ``tissue length number of lines`` equally spaced lines.
    * - tissue length number of lines
      - Number of equally spaced lines used to calculate ``tissue length``.
    * - use data specs t0 and t_final
      - If true, sets t0 as the first timepoint ID and t_final as the last timepoint ID.
    * - use reference point
      - For ``track extension velocity``: if true, the reference axis is shifted to pass through the reference point while keeping its slope. If false, the reference axis keeps its own position. Has no effect for horizontal, vertical, or perpendicular reference axes, which are always positioned through the reference point.


.. raw:: latex

   \endgroup

Plot Configurations
-------------------

Plot configurations are parameters specific to plot types. They can be modified by clicking the ``Plot Configurations`` button next to the ``Plot Type Selector``. Details about specific plot configurations can be found in the ``Plot Types`` section.

.. image:: _static/metrics/plot_configurations.png
   :alt: metric configurations
   :width: 40%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->



