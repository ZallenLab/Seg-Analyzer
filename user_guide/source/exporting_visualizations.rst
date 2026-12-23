Exporting Visualizations
========================

The ``Export Visualizations Widget`` provides tools for exporting visualizations. Visualizations can be exported directly from the viewer, or from YAML files that specify display configurations.


.. raw:: html

    <div style="margin-top:50px;"></div>  <!-- Adds vertical space -->

GUI
---

Below is the graphical user interface for the ``Export Visualizations Widget``.

.. image:: _static/exporting_visualizations/gui.png
   :alt: export visualizations gui
   :width: 95%
   :align: center

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->


- **Timepoint Selector:** Specifies the timepoints for the visualization that will be exported.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Show Timepoint Text Checkbox:** If checked, all exported timepoints will have the timepoint text displayed.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Scale Factor:** Resizes the exported image by this factor to create higher resolution shapes (minimum and default of 1, which corresponds to no resizing). See the warning below for details.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Specify ROIs Button:** Allows the user to specify regions of interest (ROIs) to export.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Export Source Selector:** Determines whether the visualization is exported from the viewer or from a YAML file.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->
    
- **Export Visualization Button:** Exports the visualization image as a ``.tif`` file and saves a corresponding YAML configuration file.



Exporting from the Viewer
-------------------------

To export a visualization from the viewer, select the ``viewer`` option in the ``Export Source Selector``. After pressing the ``Export Visualization`` button, a dialog window will appear to specify the output directory and filename. The visualization will be exported as a ``.tif`` file and will display the layers that are currently visible in the viewer. Any combination of layers can be exported, including collections, annotations, trajectories, etc. To prevent a layer from appearing in the exported visualization, toggle the eye icon in the ``layer list`` to hide it. The display configurations for each layer can be modified individually in the ``napari layer controls`` to adjust the opacity, contrast limits, blending method, etc. A YAML configuration file that specifies the visualization parameters for the exported image will also be saved in the specified output directory. These YAML files will be named ``<filename>_export_visualization_configs.yml`` and can be used to reproduce the exported visualization. Colormap bars will also be exported if any collection layers with a metric colormap are visible.

**Specifying ROIs:** By default, exporting a visualization exports the entire frame for the selected timepoints. To specify one or more regions of interest (ROIs) to export, press the ``Specify ROIs`` button before exporting the visualization. This will display a ``napari`` shapes layer named ``export visualization roi``. In this layer, one or more rectangles can be drawn to specify the ROIs. After drawing the rectangles, press the ``Export Visualization`` button. The exported visualization ``.tif`` files will have the suffix ``roi_#`` appended to the provided filename. The exported YAML file will store the display configurations for each of the ROIs.

 
.. warning::
   Shapes layers, such as the ``node-edge segmentation`` layer, may not export exactly as they appear in the viewer due to scaling. Increasing the ``scale factor`` will create higher resolution shapes in the exported image. A scale factor of 1 corresponds to no resizing. However, note that using a scale factor greater than 1 will increase the pixel dimensions of the raw image. See the ``napari export_figure`` function for more details.


Exporting from a YAML File
--------------------------

Configuration YAML files can also be used to export visualizations. To export visualizations from a YAML file, select the ``yaml file`` option in the ``Export Source Selector`` and press the ``Export Visualization`` button. A dialog window will appear to specify the YAML file to use. The currently displayed layers in the viewer will be ignored, and the visualization will reflect the configurations specified in the YAML file. YAML configuration files are saved automatically when exporting visualizations from the viewer.
