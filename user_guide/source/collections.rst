Collections
===========

The ``Collections Widget`` enables the creation of groups of structures, or collections. All metrics in Seg Analyzer are computed at the collection level. Therefore, defining collections is an essential step for analyzing and comparing structures within your datasets.

.. image:: _static/collections/example_collections.png
   :alt: collections
   :width: 95%
   :align: center

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

GUI
---

Below is the graphical user interface for the ``Collections Widget``.

.. image:: _static/collections/gui.png
   :alt: collections
   :width: 100%
   :align: center

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

- **Collection Type Dropdown Menu:** The ``Collection Type`` dropdown menu determines which collections will be displayed in the ``Collections Table``. Available structure types are ``cell``, ``node``, and ``edge``. The ``node`` and ``edge`` options are only visible if the ``Node-Edge`` mode checkbox in the main GUI is checked. 

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Create Collection Button:** Displays a dialog box to create a new collection of the structure type specified in the ``Collection Type`` dropdown menu.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Global Selection Checkbox:** When enabled, any structure added to or removed from a collection will be added or removed across all timepoints in which the structure exists. This applies to manual additions or removals and to transformations.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Collections Table:** The ``Collections Table`` contains a row for every collection of the structure type specified in the ``Collection Type`` dropdown menu. Each row contains the following features.

    .. raw:: html

        <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

  - **View Checkbox:** Toggles the visibility of the collection in the viewer.
  - **Colormap Type Dropdown Menu:** Determines the colormap type for the collection. Options include random, grayscale, uniform, and metric.
  - **Colormap Dropdown Menu:** Determines the colormap for the collection.
  - **Metric Colormap Button:** Displays the metric colormap window when a metric colormap is selected.
  - **Transform Button:** Creates a new collection by transforming the selected collection.
  - **Rename Button:** Renames the collection.
  - **Remove Button:** Deletes the collection.
  - **Info Button:** Opens a window listing the global structures in the collection. It shows the number of global structures and the number of incomplete structures, which are structures included in the collection at some, but not all, of the timepoints in which they exist. Incomplete structures are listed first along with their missing timepoints. The window updates as structures are added to or removed from the collection.

    .. raw:: html

        <div style="margin-top:20px;"></div>
        <u><b>Cell Specific</b></u>
        <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

  - **Trajectories Checkbox:** Toggles the visibility of the collection trajectories in the viewer.
  - **Trajectory Color Dropdown Menu:** Determines the color of the trajectories.
  - **Trajectory Type Dropdown Menu:** Determines the type of trajectories. Options include circles and lines.

    .. raw:: html

        <div style="margin-top:20px;"></div>
        <u><b>Node-Edge Specific</b></u>
        <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

  - **Node Radius Text Box:** Determines the radius of the nodes displayed in the collection layer. Press the ``Enter`` key after updating.
  - **Edge Width Text Box:** Determines the width of the edges displayed in the collection layer. Press the ``Enter`` key after updating.


Creating Collections
--------------------

By default, a collection is created for each structure type, containing all detected instances of that type. The collection is named ``all [structure type]s`` (e.g., “all cells”). These default collections cannot be modified and are automatically updated whenever the segmentation is updated so that they always contain all detected structures.

To create a new collection, click the ``Create Collection`` button. A dialog window will appear to enter the name for the new collection and to select a creation mode. The collection that is created will be of the structure type selected in the ``Collection Type`` dropdown menu.


.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - **Creation Mode**
     - **Description**
   * - **all structures**
     - Creates a collection containing all structures in the segmentation. Structures can be removed manually later.
   * - **empty**
     - Creates an empty collection containing no structures. Structures can be added manually later.
   * - **from structure collection**
     - Creates a collection of one structure type from a collection of a different structure type.
   * - **from structure selector**
     - Creates a collection containing the structures currently selected in the ``Structure Selector Widget``.
   * - **merge**
     - Creates a collection containing all structures from two or more selected collections.
   * - **metric criteria**
     - Creates a collection containing only the structures that meet the specified metric criteria.


Adding/Removing Structures
~~~~~~~~~~~~~~~~~~~~~~~~~~

Structures can be added to and removed from collections with a variety of tools. The layer for the collection you wish to modify must be actively selected in the ``napari layer list`` when using these tools. If the ``Global Selection`` checkbox is selected, then for any structure that is added/removed, the structure will be added/removed in all timepoints in which it exists. Otherwise, the structure will only be added/removed in the timepoint currently displayed in the viewer.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - **Tool**
     - **Description**
   * - **mouse click add/remove**
     - Double-left-click on a structure to add it to the collection. Double-right-click on a structure to remove it from the collection.
   * - **add via drag**
     - Hold down the ``A`` key, then click and drag with the left mouse button to add structures.
   * - **remove via drag**
     - Hold down the ``D`` key, then click and drag with the left mouse button to remove structures.
   * - **region selection**
     - Press the ``S`` key to create a shapes layer. Then use any of the shape tools to draw one or more shapes in the viewer. Pressing the ``A`` key will add all structures that are within the shape regions in the current timepoint. Pressing ``Shift-A`` will add all structures that are within the shape regions across all timepoints. Pressing the ``D`` key will remove all structures that are within the shape regions in the current timepoint. Pressing ``Shift-D`` will remove all structures that are within the shape regions across all timepoints.  

.. note::
   Structures are stored in collections according to their local structure IDs. As a result, a given global structure may appear in the collection for only a subset of its timepoints. If the ``Global Selection`` checkbox is selected, a given global structure will be added/removed from the collection at all timepoints the structure is present.


Metric Criteria
~~~~~~~~~~~~~~~
Allows collections to be created such that the collection will only contain structures that meet specified metric threshold criteria.


.. image:: _static/collections/metric_criteria_gui.png
   :alt: collections
   :width: 80%
   :align: center

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->


- **Source Selector:** Specifies the collection from which the new collection will be created.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Metric Type Selector:** Specifies the metric type. Available options are per timepoint and per lifetime.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - **Metric Type**
     - **Description**
   * - **per timepoint**
     - The specified metric is first computed for every local structure in the source collection. The metric criterion is then applied across the full set of computed per timepoint metrics. If no time criterion is specified, a local structure is added to the collection in each timepoint in which it meets the specified metric criterion. If a time criterion is specified, structures are added to the collection at every timepoint in which they exist in the source collection, provided the corresponding global structure satisfies both the metric and time criteria.
   * - **per lifetime**
     - Structures are added to the collection at every timepoint in which they exist in the source collection if the corresponding global structure satisfies the metric criterion.

.. note::
    For all metric types, if the ``Global Selection`` checkbox is enabled, then any structure that is added to the collection will be added at all timepoints in which it exists, regardless of whether the structure exists in the source collection for all of its timepoints.

- **Metric Selector:** Specifies the metric used to create the collection. 

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Metric Criteria Selector:** Specifies the metric criteria used to create the collection. Criteria can be defined in metric units, as a percentile, or as a ranking.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Time Criteria Selector:** Specifies the time criteria used to create the collection. Only available for per timepoint metrics, for which selecting time criteria is optional.

Below is an example of an edge collection (right) that was created to contain only the edges from the source collection (left) with angles 0-10° relative to the horizontal axis.

.. image:: _static/collections/metric_criteria_example.png
   :alt: collections
   :width: 90%
   :align: center

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->


.. warning::
    Metric collections are not automatically updated if the segmentation or tracking is modified. Therefore, all collections created via a metric threshold should be remade after the segmentation or tracking is modified.


From Structure Collection
~~~~~~~~~~~~~~~~~~~~~~~~~

Collections can be created from other structure collections. For example, a cell collection can be created from collections of nodes or edges, an edge collection can be created from collections of cells or nodes, and a node collection can be created from collections of edges or cells.

- **Include Only Homotypic Structures Checkbox:** If enabled, includes structures that only contact structures in the source collection.

Below are examples of two edge collections (right) created from a cell collection (left). One edge collection was created to include all edges from the cells in the cell collection (top), and the other edge collection was created to include only the homotypic edges from the cells in the cell collection (bottom).

.. image:: _static/collections/from_structure_collection.png
   :alt: collections
   :width: 90%
   :align: center

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->


.. note::
   If the ``Global Selection`` checkbox is enabled, then any local structure added to the collection will be added at all timepoints in which its associated global structure exists, regardless of whether the local structure contacts a structure in the source collection in every timepoint. Similarly, homotypic structures will be added at all timepoints if they are homotypic at any timepoint.


Transformations
~~~~~~~~~~~~~~~

Collections can also be created by transforming existing collections. To transform a collection, press the ``Transform`` button in the ``Collections Table`` for the collection that you would like to transform. This collection will be referred to as ``collection A``. The transform collection dialog window will be displayed. 

.. image:: _static/collections/transform_collection_gui.png
   :alt: collections
   :width: 50%
   :align: center

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

Below is a description of the available transformations. All transformations are computed per timepoint on local structures, and the timepoints to perform the transformation on can be specified using the ``Timepoint Selector``. If the ``Global Selection`` checkbox is enabled, any local structure added to the collection will be included at all timepoints in which its associated global structure exists, regardless of whether the structure contacts a structure in the source collection at every timepoint.


.. tabularcolumns:: m{\dimexpr 0.15\linewidth-2\tabcolsep-\arrayrulewidth\relax}m{\dimexpr 0.45\linewidth-2\tabcolsep-\arrayrulewidth\relax}m{\dimexpr 0.40\linewidth-2\tabcolsep-\arrayrulewidth\relax}

.. list-table::
   :header-rows: 1
   :widths: 15 45 40

   * - **Transformation**
     - **Description**
     - **Example**
   * - **duplicate**
     - Creates a new collection that contains the same structures as in collection A.
     - .. image:: _static/collections/transform_collection_duplicate.png
   * - **invert**
     - Creates a new collection that contains all structures not included in collection A.
     - .. image:: _static/collections/transform_collection_invert.png
   * - **union**
     - Creates a new collection that contains all structures that are in either collection A or collection B.
     - .. image:: _static/collections/transform_collection_union.png
   * - **intersection**
     - Creates a new collection that contains only structures that are in both collection A and collection B.
     - .. image:: _static/collections/transform_collection_intersection.png
   * - **difference**
     - Creates a new collection that contains only structures that are in collection A and not in collection B.
     - .. image:: _static/collections/transform_collection_difference.png
   * - **bordering**
     - Creates a new collection that contains only structures in collection A that contact a structure in collection B.
     - .. image:: _static/collections/transform_collection_bordering.png



Colormaps
---------


Colormaps are available to visualize collections. The colormap type for a collection can be changed using the ``Colormap Type`` dropdown menu in the ``Collections Table``. Once a colormap type is selected, the colormap can be selected using the ``Colormap`` dropdown menu in the ``Collections Table``. The available colormap types are described in the table below.


.. tabularcolumns:: m{\dimexpr 0.10\linewidth-2\tabcolsep-\arrayrulewidth\relax}m{\dimexpr 0.45\linewidth-2\tabcolsep-\arrayrulewidth\relax}m{\dimexpr 0.45\linewidth-2\tabcolsep-\arrayrulewidth\relax}

.. list-table::
   :header-rows: 1
   :widths: 10 45 45

   * - **Colormap Type**
     - **Description**
     - **Example**
   * - **random**
     - Colors the structures randomly such that adjacent structures do not have similar colors. If the ``global`` colormap option is selected, then structures that belong to the same global structure will be assigned the same color across timepoints. If the ``local`` colormap option is selected, then structures in each timepoint will be assigned colors independently from other timepoints.
     - .. image:: _static/collections/random_colormap.png
   * - **grayscale**
     - Colors the structures in grayscale such that the grayscale intensity for each structure corresponds to its structure ID. If the ``global`` colormap option is selected, then each structure will be assigned a grayscale intensity equal to its global structure ID. If the ``local`` colormap option is selected, then each structure will be assigned a grayscale intensity equal to its local structure ID (only available for cell collections).
     - .. image:: _static/collections/grayscale_colormap.png
   * - **uniform**
     - Assigns every structure the same color.
     - .. image:: _static/collections/uniform_colormap.png
   * - **metric**
     - Assigns colors to structures based on a metric value.
     - .. image:: _static/collections/metric_colormap.png

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

Metric Colormaps
~~~~~~~~~~~~~~~~

Metric colormaps enable the visualization of structures in a collection based on their metric values. To visualize a metric colormap for a collection, select ``metric`` in the ``Colormap Type`` dropdown menu in the ``Collections Table``. A dialog window will appear to select the metric to use. After selecting the metric, the metric colormap dialog window will appear, the ``Metric Colormap`` button will be enabled for the collection in the ``Collections Table``, and the name of the metric will be displayed on the button. Pressing this button will re-display the metric colormap dialog window if needed. The metric colormap dialog window can be used to modify the colormap limits and the metric used for the metric colormap.

Below is an example of a metric colormap visualizing cells based on their area using the winter colormap. Hovering the cursor over a structure in the collection will display a tooltip with information about the structure and its metric value.

.. image:: _static/collections/metric_colormap_gui.png
   :alt: collections
   :width: 100%
   :align: center

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->



**Current Metric Colormap:**
The ``Current Metric Colormap`` section displays information about the current metric colormap displayed in the viewer. It displays the metric type, the metric, the metric configurations, and the colormap limits. Additionally, the ``View Collection Metric Statistics`` button can be used to display various summary statistics for the currently selected metric, as well as a table of percentile values. The summary statistics include the ``count`` (number of structures in the collection), ``valid count`` (number of structures in the collection for which the metric was computed), and ``nan count`` (number of structures in the collection for which the metric was not computed if criteria for the structure were not met). The ``min`` and ``max`` buttons can be used to automatically update the colormap limits for the metric colormap.


**Colormap Limits Selector:**
The ``Colormap Limits Selector`` allows you to update the colormap limits for the metric colormap. The ``reset`` button resets the colormap limits to the minimum and maximum metric values in the collection. The colormap used can be changed using the ``Colormap`` dropdown menu in the ``Collections Table``. Information about specific colormaps can be found in the `Matplotlib <https://matplotlib.org/stable/users/explain/colors/colormaps.html>`_ documentation. A ``Grayscale (Metric Value)`` colormap is also available for cell collections. This colormap displays each cell in grayscale, where the shade of each cell corresponds to its metric value. 


**Metric Selector:**
The ``Metric Selector`` allows you to change the metric used for the metric colormap.

.. note::
   If a collection layer with a metric colormap is visible when exporting a visualization, then a colormap bar with the colormap limits will be exported as well.


Trajectories
------------

Cell trajectories can be visualized for a collection by enabling the ``Trajectories`` checkbox in the ``Collections Table``. Trajectories can be displayed as either circles or lines. The color of the trajectories can be modified using the ``Trajectory Color`` dropdown menu in the ``Collections Table``, either using the same random colors as the cells or a single uniform color.

.. image:: _static/collections/trajectories.png
   :alt: metric statistics
   :width: 100%
   :align: center

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->


**Circle Trajectories:**
The circle trajectories option creates a new ``napari`` shapes layer that displays circles at the centroids of each cell in the current and previous timepoints. The circles in the timepoint currently displayed in the viewer have the largest radius and opacity, and the circles in the previous timepoints will have a linearly decreasing radius and opacity. The minimum and maximum radius and opacity can be modified in the trajectories category of the ``Dataset Configurations Widget``. 


**Line Trajectories:**
The line trajectories option displays the trajectories using the ``napari`` tracks layer. Various modifications can be made to the line trajectories using the ``napari`` layer controls. 


