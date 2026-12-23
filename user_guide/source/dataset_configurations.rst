Dataset Configurations
======================

Dataset Configurations can be viewed and updated through the ``Dataset Configurations Widget`` in the main GUI. Each dataset has its own set of configurations, and the widget will display only the configurations for the current dataset. Changes to configuration parameters will only be applied after clicking the ``Update`` button. The configuration parameters are described below.

.. image:: _static/configurations/gui.png
   :alt: configurations gui
   :width: 1200px
   :align: center

.. raw:: html

    <div style="margin-top:35px;"></div>  <!-- Adds vertical space -->


binary segmentation
-------------------

**color:** Color for membrane pixels in binary segmentation layer. *Default: yellow*

**default eraser brush size:** Eraser brush size for binary segmentation layer. *Default: 5*

**default paint brush size:** Paint brush size for binary segmentation layer. *Default: 1*

**prediction color:** Color for membrane pixels in binary segmentation prediction layer. *Default: cyan*

**segmentation channel:** Channel in the raw image used to compute the binary segmentation (first channel is 1).


cellpose
--------
All configurations used for Cellpose segmentation models are described in the Cellpose API documentation. 

.. list-table::
   :align: center
   :widths: auto

   * - `Cellpose API documentation <https://cellpose.readthedocs.io/en/v3.1.1.1/api.html#cellpose.models.CellposeModel.eval>`_


cellsam
-------

All configurations used for cellSAM segmentation models are described in the cellSAM documentation. 

.. list-table::
   :align: center
   :widths: auto

   * - `cellSAM documentation <https://github.com/vanvalenlab/cellSAM/blob/master/cellSAM/model.py>`_


data specs
----------

**dataset name:** Name of dataset.

**raw dimensions order:** Order of dimensions of the raw image (e.g., ctyx). Not modifiable.

**t0:** The first timepoint used for analysis. *Default: 1*

**t final:** The final timepoint used for analysis. *Default: final timepoint*

**t res:** Time resolution in seconds.

**working directory:** Path to dataset folder. Not modifiable.

**xy res:** xy resolution in microns.



instance segmentation
---------------------

**borders:** If true, displays only cell borders in instance segmentation layer. *Default: false*

**cell id type:** If global, then uses global cell colors or uses global cell ids as grayscale pixel intensities. If local, then uses local cell colors or uses local cell ids as grayscale pixel intensities. *Default: global*

**centroids:** If true, displays centroids in instance segmentation layer. *Default: false*

**centroids radius:** Radius of centroids displayed in instance segmentation layer. *Default: 1*

**colorize:** If true, displays instance segmentation layer in color. Otherwise displays the instance segmentation in grayscale using cell ids as the intensity. *Default: true*

**long short axes:** If true, displays the long and short axes of cells in the instance segmentation layer. *Default: false*

**long short axes segmentation type:** Segmentation type used to compute long and short axes in instance segmentation layer. *Default: instance*

**min cell size:** The minimum number of pixels required for a cell to be included when computing the instance segmentation. Connected components with fewer pixels than this parameter will be converted to border pixels and assigned to adjacent cells. *Default: 6*

**neighbors:** If true, displays neighbors of selected cells in instance segmentation layer. *Default: false*

**neighbors min adjacent pixels:** Minimum number of adjacent pixels a cell must share with another cell to be considered neighbors. Used only for instance segmentation visualization. *Default: 4*

**neighbors segmentation type:** Segmentation type used to compute cell neighbors. *Default: instance*

**opacity:** Opacity of the instance segmentation layer. *Default: 0.3*
   

node edge segmentation
----------------------


**edge color:** Color of edges displayed in node-edge segmentation layer. *Default: blue*

**edge width:** Width of edges displayed in node-edge segmentation layer. *Default: 1*

**minimum edge length:** Minimum edge length in microns allowed when computing the node-edge segmentation. *Default: 0*

**node color:** Color of nodes displayed in node-edge segmentation layer. *Default: red*

**node radius:** Radius of nodes displayed in node-edge segmentation layer. *Default: 0.8*


tracking
--------

**iou threshold:** Intersection over Union (IoU) threshold for tracking algorithm. Cells in consecutive timepoints with an IoU less than this threshold will not be considered for tracking. Updating this parameter will automatically re-track. *Default: 0.1*


track lifetimes visualization
-----------------------------

**cell marker size:** Marker size for cells. *Default: 5*

**edge width:** Width of edges. *Default: 3*

**first timepoint cell marker:** Marker for cells in first timepoint. *Default: star*

**first timepoint color:** Color for structures in first timepoint. *Default: lime*

**last timepoint cell marker:** Marker for cells in last timepoint. *Default: x*

**last timepoint color:** Color for structures in last timepoint. *Default: deeppink*

**node radius:** Radius of nodes. *Default: 5*

**single timepoint cell marker:** Marker for cells that only exist in one timepoint. *Default: square*

**single timepoint color:** Color for structures that only exist in one timepoint. *Default: white*


tracking vector visualization
-----------------------------

**sampling:** Sampling frequency of vectors for grid vector position type. *Default: 5*

**vector color:** Color of vectors. *Default: red*

**vector length:** Length of vectors. *Default: 1*

**vector position type:** Position of tracking vectors. Vectors can be positioned at cell centroids or arranged in a uniform grid. *Default: cell centroids*

**vector style:** Marker style of vectors. *Default: arrow*

**vector width:** Width of vectors. *Default: 1*

trajectories
------------

**min radius:** Minimum radius for circle trajectories. *Default: 1*

**max radius:** Maximum radius for circle trajectories. *Default: 5*

**min opacity:** Minimum opacity for circle trajectories. *Default: 0.1*

**max opacity:** Maximum opacity for circle trajectories. *Default: 1*

**tail size:** Maximum number of timepoints to include in the trajectory tail. *Default: 10*


visualization
-------------

**display collections tooltip:** If true, displays info tooltip when hovering over a structure in a collection layer. *Default: true*

**display structure id tooltip:** If true, displays the structure id tooltip when hovering the cursor over a structure in the instance segmentation layer. *Default: true*

**display timepoint overlay:** If true, displays the current timepoint in the bottom left corner of the viewer. *Default: true*

**raw contrast limits max:** Maximum value of contrast limits for raw layer.

**raw contrast limits min:** Minimum value of contrast limits for raw layer.

**raw opacity:** Opacity of raw layer. *Default: 1*

**structure id tooltip structure type:** ID type displayed in the structure id tooltip. *Default: global*

**timepoint overlay units:** Units for timepoint displayed in timepoint overlay. *Default: timepoints*

