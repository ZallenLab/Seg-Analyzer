Segmentation
============

Seg Analyzer computes and maintains a multi-level hierarchical segmentation. This tiered representation allows analyses to be performed at varying levels of granularity and enables a wide range of correction tools.

.. image:: _static/segmentation/segmentation_overview.png
   :alt: segmentation overview
   :width: 100%
   :align: center

.. raw:: html

    <div style="margin-top:50px;"></div>  <!-- Adds vertical space -->

.. _binary_segmentation:

Binary Segmentation
-------------------

Seg Analyzer computes the binary segmentation directly from the raw image data using deep learning models. The binary segmentation is a mask that assigns each pixel a value of 0 for background or 1 for membrane.

.. image:: _static/segmentation/binary_segmentation/overview.png
   :alt: binary segmentation
   :width: 70%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->



GUI
^^^

Below is the graphical user interface for the ``Binary Segmentation Widget``.

.. image:: _static/segmentation/binary_segmentation/gui.png
   :alt: binary segmentation gui
   :width: 90%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->



- **Mode Selector:** Selects the mode used to compute the binary segmentation. ``Preview`` mode enables visualization of segmentations from multiple models simultaneously. ``Compute`` mode performs segmentation using a single selected model and saves the result as the binary segmentation used for subsequent segmentation processing.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Model Selector:** Used to load and select models. The ``Reset`` button restores the default set of models.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->


- **Timepoints Selector:** Selects the timepoints on which the binary segmentation will be computed. In ``Preview`` mode, this is automatically set to the current timepoint in the viewer.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Region Selector:** Enables the selection of specific regions for computing the binary segmentation. This can be used in both ``Preview`` and ``Compute`` modes. If no regions are drawn, segmentation is computed for the entire frame.

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->



Foundational Deep Learning Models
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Seg Analyzer currently supports three types of foundational models for binary segmentation: Cellpose, µSAM, and CellSAM. These models are available automatically if their software packages are successfully installed. See the :ref:`foundational_models` section for more details on installation. To adjust model parameters, Cellpose and CellSAM have their own categories in the ``Dataset Configurations Widget``. See the :doc:`dataset_configurations` section for more details.

.. list-table::
    :widths: 2 4 2
    :header-rows: 1

    * - Model Type
      - Model Names
      - Documentation Links
    * - Cellpose
      - - cellpose_cyto
        - cellpose_cyto2
        - cellpose_cyto3
      - `Cellpose <https://cellpose.readthedocs.io/en/v3.1.1.1/models.html>`_
    * - µSAM
      - - microsam_vit_b_lm
        - microsam_vit_l_lm
        - microsam_vit_t_lm
      - `µSAM <https://computational-cell-analytics.github.io/micro-sam/micro_sam.html>`_
    * - CellSAM
      - - cellsam_extra
        - cellsam_general
      - `CellSAM <https://cellsam.deepcell.org/>`_


.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

Loading Custom Deep Learning Models
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
Custom deep learning models can also be used to compute the binary segmentation. Supported models include both custom PyTorch models and custom-trained ``cellpose (cyto3)`` models trained using the `Cellpose API <https://cellpose.readthedocs.io/en/latest/api.html>`_. Custom PyTorch models must use architectures that accept a 2D single-channel image as input and produce a 2D single-channel image as output. To load custom models, click the ``Load Models`` button. A dialog box will appear, allowing you to select a directory. Only PyTorch files with a ``.pth`` extension located in the top level of the selected directory will be loaded. To ensure the model loads successfully, follow the steps below:

#.  The ``.pth`` file must contain a Python dictionary with the following key-value pairs. 

    .. code-block:: none

        {
            'model_state_dict': <model state dictionary from model.state_dict()>,
            'model_class_name': <module/class name> 
        }

    For models trained with a custom architecture, the ``model_class_name`` must match both the module filename (without ``.py``) and the class name that defines the model inside that module. For models trained using the ``Cellpose`` API, set ``model_class_name`` to ``'cellpose'``.

#.  For models trained with a custom architecture, the Python module (``.py`` file) containing the PyTorch class that was used to train the model must be copied into the ``seg_analyzer/core/binary_segmentation_models/`` folder. The name of the Python module file (without ``.py``) must match the class name that defines the model. This step can be ignored for models trained using the ``Cellpose`` API. Below is a sample Python module that defines a custom UNet++ model.


    .. raw:: html

       <div style="text-align: center;">

    :download:`UNET_PLUS_PLUS.py <_static/segmentation/binary_segmentation/UNET_PLUS_PLUS.py>`

    .. raw:: html

        <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->



Successfully loaded models are added to the dropdown menu in the ``Model Selector``. Even if a model loads successfully, it may still cause errors during the computation of binary segmentation for various reasons. In such cases, an error message will appear during prediction to help with debugging. The ``Reset`` button can be used to remove any custom models that have been loaded.

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

Custom Models (Zallen Lab)
^^^^^^^^^^^^^^^^^^^^^^^^^^

In addition to the foundational models, we are releasing models that were trained on our data. The following models are included in the first release and are available on GitHub.

- `https://github.com/ZallenLab/cellpose-axial-mesoderm-segmentation-model <https://github.com/ZallenLab/cellpose-axial-mesoderm-segmentation-model>`_
- `https://github.com/ZallenLab/fly-beta-catenin-GFP-segmentation-model <https://github.com/ZallenLab/fly-beta-catenin-GFP-segmentation-model>`_
- `https://github.com/ZallenLab/fly-resille-GFP-segmentation-model <https://github.com/ZallenLab/fly-resille-GFP-segmentation-model>`_
- `https://github.com/ZallenLab/fly-spider-GFP-segmentation-model <https://github.com/ZallenLab/fly-spider-GFP-segmentation-model>`_


.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

Previewing Models
^^^^^^^^^^^^^^^^^

To compare and evaluate segmentation outputs from multiple models simultaneously, select ``Preview`` in the ``Mode Selector``, then choose any combination of models in the ``Model Selector``. If you wish to view the binary segmentation for a specific region only, click the ``Select Region`` button. This will display a ``napari`` shapes layer named ``region selector - binary segmentation``, and you can use any of the shape tools to draw shapes around the desired regions. If no regions are selected, the binary segmentation will be computed for the entire frame. Finally, click the ``Preview Binary Segmentation`` button, which will compute the binary segmentation only for the regions selected in the timepoint currently displayed in the viewer.

.. image:: _static/segmentation/binary_segmentation/preview_models.png
   :alt: loading custom models
   :width: 100%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

As shown above, the binary segmentation is computed for the selected models and displayed in separate layers in grid mode. Hovering over a segmentation with the cursor displays a tooltip showing the model name. A separate window also opens, providing tools to adjust the binary segmentation. Here, you can modify the segmentation threshold and apply morphological operations to refine and improve the segmentation output.

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

.. image:: _static/segmentation/binary_segmentation/adjust_binary_seg.png
   :alt: loading custom models
   :width: 60%
   :align: center

.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->


- **Threshold Slider:** Sets the threshold used to classify pixels as background or membrane. This only applies to models that predict probabilities. A lower threshold includes more pixels, while a higher threshold is more selective. The slider will only appear in the GUI if at least one model that predicts probabilities is selected.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Morphological Operations:** Applies morphological operations to the binary segmentation.

  .. raw:: html

      <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

  - **Dilate:** Expands regions of segmented pixels.
  - **Erode:** Shrinks regions of segmented pixels. 
  - **Skeletonize:** Reduces segmented regions to a one-pixel-wide skeleton.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->


- **Reset Binary Segmentation Previews Button:** Returns the segmentations to their initial output from the models, discarding any user adjustments.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

.. note::
    The binary segmentation cannot be saved at this step. Any adjustments made are for experimentation only and will be lost after clicking the ``Exit Preview Binary Segmentation Mode`` button. Using any of these features will not overwrite any previously computed binary segmentation.

.. _compute_binary_segmentation:

Computing the Binary Segmentation
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Once you have selected a model, select ``Compute`` in the ``Mode Selector`` and choose the desired model in the ``Model Selector``. Specify the timepoints to compute the binary segmentation for in the ``Timepoints Selector``, and use the ``Region Selector`` as described above if you only want to compute the binary segmentation for specified regions. Then click the ``Compute Binary Segmentation`` button.

.. image:: _static/segmentation/binary_segmentation/compute_binary_seg.png
   :alt: compute binary segmentation
   :width: 100%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->


As shown above, the binary segmentation is computed and displayed in a ``napari`` labels layer named ``binary segmentation prediction``. A separate window also opens, providing tools to adjust the binary segmentation (described above in the previewing models section), as well as the option to either accept or reject the segmentation.

.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->

.. image:: _static/segmentation/binary_segmentation/adjust_binary_seg_compute.png
   :alt: compute binary segmentation
   :width: 60%
   :align: center

.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->

If you are satisfied with the binary segmentation prediction, click the ``Accept Binary Segmentation Prediction`` button. This will re-display the binary segmentation in the ``binary segmentation prediction`` layer in a new ``napari`` labels layer named ``binary segmentation``. The binary segmentation will be saved automatically to the ``working directory`` and will be reloaded automatically if the dataset is opened again. By default, the binary segmentation predictions are shown in cyan and the final accepted binary segmentation is displayed in yellow. These colors can be customized by modifying the ``prediction color`` and ``color`` configurations in the ``binary segmentation`` category of the ``Dataset Configurations Widget``.


.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->

.. image:: _static/segmentation/binary_segmentation/binary_seg.png
   :alt: compute binary segmentation
   :width: 80%
   :align: center

.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->

.. note::
 The features described above for previewing and computing the binary segmentation can be used again at any point during dataset processing or analysis. If a previous ``binary segmentation`` layer exists, it will only be overwritten for the specified regions and timepoints. If the tools provided are not sufficient to achieve an accurate segmentation, the ``binary segmentation`` layer can be modified directly using the ``napari`` paintbrush and eraser tools. See the :ref:`segmentation_corrections` section for more details.



.. _instance_segmentation:

Instance Segmentation
---------------------

Once the binary segmentation is generated, the next step is to compute the instance segmentation to identify individual cells. In the instance segmentation, each pixel is assigned either a positive integer representing a unique cell ID, or 0 to indicate background.

.. image:: _static/segmentation/instance_segmentation/instance_seg.png
   :alt: instance segmentation
   :width: 70%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->


GUI
^^^

Below is the graphical user interface for the ``Instance Segmentation Widget``.

.. image:: _static/segmentation/instance_segmentation/gui.png
   :alt: instance segmentation gui
   :width: 60%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Timepoints Selector:** Selects the timepoints for which the instance segmentation will be computed.


Computing the Instance Segmentation
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

To compute the instance segmentation, click the ``Compute Instance Segmentation`` button. This will compute the instance segmentation from the ``binary segmentation`` layer for the specified timepoints in the ``Timepoints Selector``. A new ``napari`` image layer named ``instance segmentation`` will be created as shown below. The instance segmentation will be saved automatically to the ``working directory`` and will be reloaded automatically if the dataset is opened again.

.. image:: _static/segmentation/instance_segmentation/instance_seg_2.png
   :alt: instance segmentation
   :width: 80%
   :align: center

.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->

A custom algorithm based on connected component labeling is used to convert the binary segmentation into the instance segmentation. Enclosed regions of background pixels (value 0) in the binary segmentation are assigned a unique cell ID, which we refer to as a ``local cell ID``. Membrane pixels (value 1) in the binary segmentation are then assigned to cells or to the background based on their proximity to neighboring cells. 

.. note::
    The ``min cell size`` configuration in the ``Dataset Configurations Widget`` can be used to tune the algorithm. Changing this configuration does not automatically recompute the instance segmentation; it is only applied when the instance segmentation is recomputed from the binary segmentation, either after segmentation corrections are made or by clicking the ``Compute Instance Segmentation`` button. See the :doc:`dataset_configurations` section for more details.


Visualization
^^^^^^^^^^^^^

Various tools are available to modify the visualization of the ``instance segmentation`` layer. These tools do not modify the underlying data and are only for visualization purposes. 

**Structure Selector**

The ``Structure Selector Widget`` in the main GUI can be used to visualize individual cells. Cells can be selected by entering their IDs directly into the ``Structure ID Text Box``, as described in the :doc:`gui_overview` section, or by using the shortcut tools outlined below. To use the shortcut tools, ensure the ``instance segmentation`` layer is selected as the active layer in the ``napari layer list``.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - **Tool**
     - **Description**
   * - **mouse click add/remove**
     - Double-left-click on a cell to add or remove it from the visualized cell IDs in the ``Structure Selector Widget``.
   * - **add/remove via drag**
     - Hold down the ``Shift`` key, then click and drag with the left mouse button to add or remove visualized cell IDs from the ``Structure Selector Widget``.
   * - **reset**
     - Double-right-click anywhere in the viewer to reset the ``Structure Selector Widget`` to visualize all cells.


**Dataset Configurations**

Various configurations are available in the ``instance segmentation`` category of the ``Dataset Configurations Widget`` to modify the visualization of the ``instance segmentation`` layer. See the :doc:`dataset_configurations` section for more details. Below is an example visualization highlighting the borders, centroids, and neighbors of two cells.


.. image:: _static/segmentation/instance_segmentation/visualization.png
   :alt: instance seg visualization
   :width: 90%
   :align: center

.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->




.. _node_edge_segmentation:

Node-Edge Segmentation
----------------------

While the instance segmentation is sufficient for many types of analyses, representing cells as a polygonal lattice of nodes and edges can be useful for analyses of cell topology and node and edge behaviors. This representation is referred to as the node-edge segmentation.


.. image:: _static/segmentation/node_edge_segmentation/node_edge_seg.png
   :alt: node-edge segmentation
   :width: 70%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

GUI
^^^

Below is the graphical user interface for the ``Node Edge Segmentation Widget``.

.. image:: _static/segmentation/node_edge_segmentation/gui.png
   :alt: node edge segmentation gui
   :width: 60%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Timepoints Selector:** Selects the timepoints for which the node-edge segmentation will be computed.


Computing the Node-Edge Segmentation
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

To compute the node-edge segmentation, click the ``Compute Node-Edge Segmentation`` button. This will compute the node-edge segmentation from the ``instance segmentation`` layer for the specified timepoints in the ``Timepoints Selector``. Alternatively, you can enable the ``Node-Edge Mode`` checkbox in the main GUI. A new ``napari`` shapes layer named ``node-edge segmentation`` will be created as shown below. The node-edge segmentation will be saved automatically to the ``working directory`` and will be reloaded automatically if the dataset is opened again.

.. image:: _static/segmentation/node_edge_segmentation/node_edge_seg_2.png
   :alt: instance segmentation
   :width: 80%
   :align: center

.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->

A custom algorithm is used to convert the instance segmentation into the node-edge segmentation. In each timepoint, each edge and node is assigned a ``local ID``. The ``Structure Selector Widget`` in the main GUI can be used to visualize individual edges and nodes based on their IDs.

.. note::
    The ``minimum edge length`` configuration in the ``Dataset Configurations Widget`` can be used to tune the algorithm. Changing this configuration does not automatically recompute the node-edge segmentation. The new configuration is only applied when the node-edge segmentation is recomputed from the instance segmentation, either after segmentation corrections are made or by clicking the ``Compute Node-Edge Segmentation`` button. See the :doc:`dataset_configurations` section for more details.

.. WARNING:: For large datasets, the ``node-edge segmentation`` layer may slow down the program. Disabling the ``Node-Edge Mode`` checkbox in the main GUI will hide the layer and prevent node-edge processing, improving performance. The underlying node-edge segmentation data will not be deleted and can be restored by re-enabling the checkbox. If binary segmentation corrections were made, re-enabling the checkbox will recompute the node-edge segmentation.




.. _segmentation_corrections:

Corrections
-----------

A comprehensive set of correction tools is provided to correct the segmentation at multiple levels. Corrections can be made to the binary or node-edge segmentations, and all related segmentations are automatically updated to ensure consistency. To use the segmentation correction tools, enable the ``Segmentation Corrections Mode`` checkbox in the main GUI.

.. Note:: To make segmentation corrections, the appropriate layer must be active. To activate a layer, select it in the ``layer list``. See below for the required layer for each correction type.



Binary Segmentation
^^^^^^^^^^^^^^^^^^^

.. Warning:: Any corrections made to the binary segmentation will result in a full recomputation of the instance and node-edge segmentations for the affected timepoints. As a result, fine-grained node-edge corrections may not be preserved. It is therefore recommended to correct the binary segmentation first, before making adjustments to the node-edge segmentation. Edge and node IDs also change, so existing edge and node collections may become incorrect and should be recreated.


The binary segmentation can be edited using the ``napari`` paintbrush and eraser tools in the ``Layer Controls`` panel of the ``binary segmentation`` layer. Pressing the ``B`` key will activate the binary segmentation layer if it is not already active; if it is currently active, pressing ``B`` will toggle between the paintbrush and eraser tools. Once edits are complete, press the ``Enter`` key to apply the corrections. This will update the segmentations for all timepoints where the binary segmentation was modified. All changes are saved automatically. A video demonstrating binary segmentation corrections is shown below.

.. raw:: html

    <div style="text-align: center;">
    <video width="800" height="450" controls>
      <source src="_static/segmentation/corrections/binary_segmentation_corrections.mp4" type="video/mp4">
      Binary Segmentation Corrections
    </video>
    </div>


.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->


.. note::
    Alternatively, if there are large regions with binary segmentation errors, you can recompute the binary segmentation for these regions with different segmentation models using the ``Region Selector`` tool in the ``Binary Segmentation Widget``. Only the binary segmentation within the selected regions will be updated. See the :ref:`compute_binary_segmentation` section for more details.






Node-Edge Segmentation
^^^^^^^^^^^^^^^^^^^^^^

.. WARNING:: Any corrections made to the node-edge segmentation will also update the binary and instance segmentations for the affected cells, so that all segmentations stay aligned. This may alter the existing binary segmentation, but only for the cells affected by the correction.

The node-edge segmentation can be corrected using the keyboard shortcuts listed in the table below. Ensure that the ``node-edge segmentation layer`` is active to use these shortcuts. Corrections to the node-edge segmentation will update the binary and instance segmentations only for the affected cells. All changes are saved automatically. A video demonstrating node-edge segmentation corrections is provided below.

.. raw:: html

    <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

.. list-table::
    :widths: 1 3
    :header-rows: 1

    * - Operation
      - Directions
    * - Add Edge
      - While holding the ``A`` key, left-click and drag from the desired start point to the desired end point of the new edge. Release the mouse to complete the edge.
    * - Collapse Edge
      - While holding the ``C`` key, hover over an edge, then left-click on the edge at the desired location for the new node.
    * - Delete Edge
      - While holding the ``D`` key, hover over an edge, then left-click on the edge to delete the edge.
    * - Expand Node by Cells
      - While holding the ``X`` key, left-click the two cells to create an edge between them.
    * - Expand Node by Nodes
      - While holding the ``N`` key, left-click the desired locations for the two new nodes.
    * - Move Node
      - While holding the ``M`` key, hover over a node, then left-click and drag the node to the desired location. Release the mouse to update the segmentation.

.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->


.. raw:: html

    <div style="text-align: center;">
    <video width="800" height="450" controls>
      <source src="_static/segmentation/corrections/node_edge_segmentation_corrections.mp4" type="video/mp4">
      Node-Edge Segmentation Corrections
    </video>
    </div>


.. raw:: html

    <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->


.. note::
    Both binary and node-edge segmentation corrections can be undone by pressing ``Shift + Z``. This will revert the segmentation to its previous state for the current timepoint displayed in the viewer.


