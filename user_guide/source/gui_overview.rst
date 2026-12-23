GUI Overview
============

Seg Analyzer is a ``napari`` plugin that takes advantage of the powerful interface and tools in ``napari``. The built-in ``napari`` tools (indicated by the green boxes) are located to the left of the ``napari`` viewer. Seg Analyzer-specific widgets (indicated by the blue boxes) are located to the right of the ``napari`` viewer. Some commonly used widgets are displayed in the main GUI, while all other Seg Analyzer widgets can be opened using the ``Display Widget`` button located at the bottom of the main GUI.


.. image:: _static/gui/gui_overview.png
   :alt: gui overview
   :width: 1200px
   :align: center

.. raw:: html

    <div style="margin-top:35px;"></div>  <!-- Adds vertical space -->


.. raw:: html

   <p style="font-size:25px; font-weight:bold;">
   Widgets
   </p>

- **Data Loading:** Enables loading and toggling between datasets (see :doc:`data_loading` section).

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->


- **Dataset Configurations:** Provides tools to view and modify configuration settings for each dataset (see :doc:`dataset_configurations` section).

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Modes:** Contains checkboxes used to switch between different functional modes.

    .. raw:: html

        <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

  - **Segmentation Corrections:** Enables the use of binary segmentation and node-edge segmentation correction tools.
  - **Node-Edge:** Enables computation of the node-edge segmentation.
  - **Tracking:** Enables tracking.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Structure Selectors:** Enables visualization of selected structures (cells, nodes, edges). 

   .. raw:: html

       <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

   .. image:: _static/gui/structure_selector_gui.png
      :alt: structure selector gui
      :width: 50%
      :align: center

   .. raw:: html

       <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->


   - **Structure ID Type Radio Buttons:** If ``global`` is selected, global structure IDs are displayed in the ``Structure ID Text Box``; otherwise, local IDs will be displayed.

   - **Structure ID Text Box:** Displays the selected structure IDs. If ``all`` is entered, all detected structures are displayed in the viewer. Structure IDs can be entered in the text box as comma-separated lists, with consecutive ID ranges denoted with hyphens (e.g., ``3,5,10-15,25``). Press the ``Enter`` key to update the selected structures in the viewer.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Binary Segmentation:** Provides tools to create the binary segmentation, including previewing segmentations from deep learning models, refining the segmentation using morphological operations, and applying different segmentation models to specific regions (see :ref:`binary_segmentation` section).

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Instance Segmentation:** Provides tools to create the instance segmentation (see :ref:`instance_segmentation` section).

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Node-Edge Segmentation:** Provides tools to create the node-edge segmentation (see :ref:`node_edge_segmentation` section).

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Tracking:** Provides tools to correct and visualize the tracking (see :doc:`tracking` section).

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Collections:** Provides tools to create groups of structures and visualizations (see :doc:`collections` section).

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Metrics:** Provides tools to plot and export metrics (see :doc:`metrics` section).

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Export Visualizations:** Provides tools to export visualizations (see :doc:`exporting_visualizations` section).

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Annotations:** Provides tools to create annotations (see :doc:`annotations` section).

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Batch Metric Colormaps:** Provides tools to export metric colormap visualizations in batches (see :doc:`batch_metric_colormaps` section).



