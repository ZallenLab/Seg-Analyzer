Data Loading
============

The ``Data Loading Widget`` enables loading and toggling between datasets.

GUI
---

Below is the graphical user interface for the ``Data Loading Widget``.

.. image:: _static/data_loading/gui.png
   :alt: data loading gui
   :width: 80%
   :align: center

.. raw:: html

 <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Load Dataset(s) Button:** Opens a dialog window to select datasets to load. If the selected directory contains a file named ``raw.tif``, only that directory will be loaded as a dataset. Otherwise, batch loading is attempted: all top-level folders in the selected directory are searched for a ``raw.tif`` file. Any folder containing this file will be loaded as a dataset.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Dataset Selector:** A dropdown menu to select the dataset displayed in the viewer.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Remove Dataset Button:** Removes the current dataset from the ``Dataset Selector``.

Loading a New Dataset
---------------------

To create a new dataset, follow these steps:

1. Create a folder that will serve as the ``working directory`` for the new dataset. Copy the image file you want to analyze into this folder. The file must be in ``.tif`` format and must be renamed ``raw.tif``. It is recommended to give the ``working directory`` a descriptive name for record-keeping (e.g., ``wildtype_1``). The raw image file can contain up to four dimensions: channels, time, y, and x. Seg Analyzer can be used to analyze 2D or 2D+t datasets, but does not support the analysis of multiple z-planes.

   .. note::
      Seg Analyzer is designed to support analysis of 2D and 2D+t datasets only. Images with multiple z-planes are currently not supported, though z-stacks in principle can be segmented and corrected in Seg Analyzer by treating each z-plane as a timepoint. These images should be exported into other programs for analysis, as metrics in Seg Analyzer may not work as intended when z-stacks are analyzed.

   .. image:: _static/data_loading/loading_raw.png
      :alt: loading raw
      :width: 75%
      :align: center

   .. raw:: html

    <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

   a. **Binary Segmentation (optional):** If you already have a binary segmentation for the dataset, you can load it by creating a folder within the ``working directory`` called ``binary_segmentation``, and placing the individual binary segmentation files for each timepoint in this folder, naming them ``t1.tif``, ``t2.tif``, and so on. 


      .. image:: _static/data_loading/loading_binary.png
         :alt: loading binary segmentation
         :width: 75%
         :align: center

      .. raw:: html

         <div style="margin-top:10px;"></div>  <!-- Adds vertical space --> 

      .. note::
            Background pixels in the binary segmentation files must have a value of ``0``; any non-zero pixel will be assigned to the cell membrane.

   .. raw:: html

      <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

   b. **Instance Segmentation (optional):** If you already have an instance segmentation for the dataset, you can load it by creating a folder within the ``working directory`` called ``instance_segmentation``, and placing the individual instance segmentation files for each timepoint in this folder, naming them ``t1.tif``, ``t2.tif``, and so on.

      .. image:: _static/data_loading/loading_instance.png
         :alt: loading instance segmentation
         :width: 75%
         :align: center

      .. raw:: html

         <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

      .. note::
            Instance segmentation files must be grayscale images that assign each cell a unique integer value. Pixels with a value of ``0`` will be considered background.

.. raw:: html

   <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

2. To load the dataset, press the ``Load Dataset(s)`` button and select the ``working directory`` you just created. The first time a dataset is loaded, you will be prompted for the following information:

   .. raw:: html

      <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

   - **Dataset Name:** The name of your dataset.

   .. raw:: html

    <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

   - **Number of Timepoints and Channels:** The number of timepoints and channels in the dataset. If the dataset consists of only one channel and a single timepoint (i.e., a 2D dataset), this dialog will not appear.

   .. raw:: html

    <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

   - **Image Resolution:** The XY pixel resolution in microns and the time resolution in seconds.

    .. raw:: html

      <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

   - **Segmentation Channel:** For datasets with more than one channel, the channel to use for segmentation.


.. raw:: html

   <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->


3. If the dataset loads successfully, a ``napari`` image layer named ``raw`` will appear in the ``layer list``. If a binary segmentation was provided, then a ``napari`` labels layer named ``binary segmentation`` will be created. If an instance segmentation was provided, then both a ``binary segmentation`` layer and a ``napari`` image layer named ``instance segmentation`` will be created.

.. image:: _static/data_loading/successfully_loaded.png
   :alt: data successfully loaded
   :width: 75%
   :align: center

.. raw:: html

   <div style="margin-top:30px;"></div>  <!-- Adds vertical space -->



