Tracking
========

The ``Tracking Widget`` provides interactive tools for editing and visualizing tracking.


GUI
---

Below is the graphical user interface for the ``Tracking Widget``.

.. image:: _static/tracking/gui.png
   :alt: tracking gui
   :width: 90%
   :align: center

.. raw:: html

 <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Timepoints Selector:** Selects the timepoints on which to compute the tracking.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Track Button:** Computes the tracking for the timepoints specified in the ``Timepoints Selector``.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Recompute Tracking Vector Field Checkbox:** If enabled, recomputes the tracking vector field when the ``Track`` button is clicked. 

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Track Lifetimes Visualization Checkboxes:** Displays visualizations that highlight the first and last timepoints of structures.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Tracking Vector Field Editor:** Displays the tracking vector field and allows the tracking vector field to be recomputed for local regions.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Cosine Similarity Threshold Editor:** Displays the cosine similarity thresholds and allows for manual adjustment of their values.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Force Tracks Button:** Displays the force tracks window which provides tools to manually correct tracking errors. 

.. raw:: html

 <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Tracking Corrector:** Displays the tracking corrector window which displays potential tracking mistakes and allows for tracking corrections using the forced tracks functions.

.. raw:: html

 <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->



Tracking Algorithm
------------------

The tracking algorithm tracks cells between successive timepoints, taking into account the degree of cell overlap and the direction of movement. After cells are tracked, the nodes and edges are tracked using the cell tracking information. The tracking is automatically computed when the ``Tracking Mode`` checkbox is enabled in the main GUI. The steps below describe the tracking algorithm. 


1) To track cells between successive timepoints, the intersection over union (IoU) score is computed between the instance segmentations of cells at consecutive timepoints. The IoU scores are then processed in descending order, creating associations between cells as long as the IoU is above the ``iou threshold`` configuration. This configuration can be modified in the ``tracking`` category of the ``Dataset Configurations Widget``.


.. image:: _static/tracking/iou.png
   :alt: IoU visualization
   :width: 100%
   :align: center

.. raw:: html

 <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->


.. Note:: The IoU score for two cells ranges from 0 to 1 (inclusive). An IoU of 0 indicates no overlap between the cells, while an IoU of 1 indicates that they are identical. A higher ``iou threshold`` requires greater overlap between cells in order to associate them. For datasets where there is minimal cell movement or shape change between timepoints, it is recommended to use a higher ``iou threshold``. If the cells move significantly or change shape between timepoints, it is recommended to use a lower ``iou threshold``. Changing the ``iou threshold`` configuration automatically results in retracking for all timepoints.


2) After computing the initial tracking of all cells between timepoints using the IoU scores, the tracking vector field is calculated. The tracking vector field approximates the direction of cell movement across the entire image. At each timepoint (except the final one), every pixel is assigned a vector. Initially, all pixels within a given timepoint are assigned the same vector, corresponding to the average displacement of all cells tracked between that timepoint and the next timepoint using the initial IoU-based tracking.


.. image:: _static/tracking/vector_field.png
   :alt: tracking vector field
   :width: 50%
   :align: center

.. raw:: html

 <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

.. Note:: The tracking vector field is computed the first time the dataset is tracked and is only recomputed again if the ``Track`` button is clicked while the ``Recompute Tracking Vector Field`` checkbox is enabled. Otherwise, the tracking algorithm will always use the initial tracking vector field, even if the segmentation has been modified. See the :ref:`tracking_vector_field` section for instructions on how to visualize and modify the tracking vectors.


3) The previously computed IoU scores are then processed again in descending order. This time, associations between cells are created only if both the IoU exceeds the ``iou threshold`` configuration and the cosine similarity score between the displacement vector of the candidate cell pair and the tracking vector field exceeds the ``cosine similarity threshold``. The displacement vectors are calculated between the centroids of the cells in successive timepoints, and the tracking vector field used is the vector assigned to the pixel corresponding to the centroid of the cell at timepoint *t*. See the :ref:`cosine_similarity_thresholds` section for details on how to visualize and modify the cosine similarity thresholds. 

.. image:: _static/tracking/cosine_similarity.png
   :alt: cosine similarity
   :width: 70%
   :align: center

.. raw:: html

 <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->



4) At this point, each cell is assigned a unique ``global cell ID``. The nodes and edges are then tracked using the cell tracking information. In cases where two cells, each defined by a single global cell ID, make contact at a single point, this edge is assigned a unique global edge ID. Similarly, nodes that share cells with the same ``global cell ID``, and do not contain other cells, are assigned a unique ``global node ID``. Note that global edge and node IDs can skip timepoints, whereas global cell IDs must always exist in consecutive timepoints. 

5) In cases where two cells have multiple contact points, each edge is assigned a unique ``global edge ID``. Each edge is tracked to the edge with the closest midpoint in the previous timepoint.

.. WARNING:: The tracking algorithm is optimized for cells that move minimally between consecutive timepoints. If there is little or no overlap between cells in successive timepoints, the algorithm may perform poorly, and significant manual corrections will likely be required.



Track Lifetimes Visualization
-----------------------------

The track lifetimes visualization allows the visualization of the beginning and end of each cell, edge, or node track. These visualizations can be helpful for identifying tracking and segmentation errors. To view the track lifetimes visualization, check the ``Track Lifetimes Visualization Checkbox`` for the desired structure type. This will create a new ``napari`` layer that highlights the first timepoint and last timepoint of each structure. Structures that exist in only one timepoint are assigned a different color. The colors, node radius, edge width, and cell marker types can be modified using configurations in the ``track lifetimes visualization`` category of the ``Dataset Configurations Widget``.


.. image:: _static/tracking/track_lifetimes.png
   :alt: track lifetimes
   :width: 90%
   :align: center

.. raw:: html

 <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->


.. _tracking_vector_field:

Tracking Vector Field
---------------------

The tracking vector field assigns a vector to every pixel in each timepoint (except for the last timepoint), representing the estimated direction of cell movement from that timepoint to the next. The tracking vectors are used to improve accuracy by enforcing consistency with the overall direction of motion. After the tracking is first computed, all pixels within a given timepoint are assigned the same vector, which is the average displacement of all cells tracked between that timepoint and the subsequent timepoint using the initial IoU-based tracking.


Visualization
^^^^^^^^^^^^^

To view the tracking vector field, enable the ``Tracking Vector Field`` checkbox. This will create a new ``napari`` vectors layer named ``tracking vector field``, which displays the tracking vectors at various locations. The tracking vectors can be displayed either at the cell centroids or by sampling the vectors in a grid pattern. The vector position type and various other visualization configurations can be modified in the ``tracking vector visualization`` category of the ``Dataset Configurations Widget``. A cursor tooltip will also be displayed, showing the exact tracking vector and cosine similarity threshold at each pixel location.

.. image:: _static/tracking/tracking_vector_field_viz.png
   :alt: tracking vector field visualization
   :width: 90%
   :align: center

.. raw:: html

 <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

Modifying the Vectors
^^^^^^^^^^^^^^^^^^^^^

The tracking vector field is computed only the first time tracking is run for a dataset. When segmentation or tracking corrections are made, the tracking vector field is not updated, and the original field is used for tracking. The tracking vector field can be recomputed by clicking the ``Track`` button while the ``Recompute Tracking Vector Field`` checkbox is enabled. This will update the tracking vector field using the current instance segmentation and recompute the tracking. This approach assigns the same average displacement vector to every pixel in each timepoint.

**Updating Local Regions**

If cell movement patterns differ between regions within the dataset, it may be helpful to modify the tracking vector field locally. To do this, click the ``Update Tracking Vector Field`` button. This button is only enabled if the ``Tracking Vector Field`` checkbox is selected. A new ``napari`` shapes layer named ``update tracking vector field`` will be created. Use any shapes tool to draw the specific regions where you want to update the tracking vector field and then press the ``Enter`` key. A dialog window will appear providing options to either use a custom vector or to recompute the vectors from the tracking. If ``custom vector`` is selected, fields for entering the vector components will appear in the same dialog. Otherwise, the tracking vector field will be recomputed from the tracking information as described in the Tracking Algorithm section, using only the cells within the specified shape regions. The tracking vectors will only be updated for the timepoints specified in the ``Timepoints Selector``.


.. image:: _static/tracking/modify_tracking_vector_field.png
   :alt: modify tracking vector field
   :width: 95%
   :align: center

.. raw:: html

 <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->


.. _cosine_similarity_thresholds:

Cosine Similarity Thresholds
----------------------------

The cosine similarity threshold determines to what degree the direction of movement for a potential track must be similar to the direction of the vector in the tracking vector field. The cosine similarity threshold can range from -1 to 1, with -1 meaning that any direction is accepted (effectively ignoring the tracking vector field) and 1 indicating that the vector must have the same direction for cells to be associated with a single track. A threshold of 0 indicates that the vectors must be within 90 degrees of each other. Each pixel in every timepoint is assigned a cosine similarity threshold, and initially all thresholds are set to -1. 

.. Note:: If cell movements are uncoordinated or limited, it is recommended to set the cosine similarity threshold at -1, which will ignore the tracking vector field and track only based on the IoU scores. Increasing the cosine similarity threshold is useful in regions where there is minimal overlap between cells in successive timepoints and uniform directional movement.

Visualization
^^^^^^^^^^^^^

To view the cosine similarity thresholds, enable the ``Cosine Similarity Thresholds`` checkbox. This will create a new ``napari`` image layer named ``cosine similarity thresholds`` that displays a grayscale image in which each pixel's intensity value corresponds to its cosine similarity threshold. A cursor tooltip will also be displayed, showing the tracking vector and cosine similarity threshold at each pixel location.


Modifying the Thresholds
^^^^^^^^^^^^^^^^^^^^^^^^

To update the cosine similarity thresholds for local regions, click the ``Update Cosine Similarity Thresholds`` button. This button is only enabled if the ``Cosine Similarity Thresholds`` checkbox is selected. A new ``napari`` shapes layer named ``update cosine similarity thresholds`` will be created. Use any shapes tool to draw the specific regions where you want to update the cosine similarity thresholds and then press the ``Enter`` key. A dialog window will appear to enter the desired threshold. The cosine similarity thresholds will only be updated for the timepoints specified in the ``Timepoints Selector``, and the tracking will be recomputed.


Correcting Tracks
-----------------

After tuning the tracking algorithm, tracking errors may still be present. The tools below provide manual and semi-automated tools to correct the tracking.

Force Tracks
^^^^^^^^^^^^

To manually correct tracks, click the ``Force Tracks`` button to display the force tracks window. There are four types of forced tracks: start, link, end, and divide.

.. image:: _static/tracking/forced_tracks.png
   :alt: forced tracks
   :width: 70%
   :align: center

.. raw:: html

 <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

- **Timepoint Selector:** Displays the timepoint ID for the forced tracks displayed in the ``Forced Tracks Table``.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Forced Tracks Table:** Displays the forced tracks for the timepoint selected in the ``Timepoint Selector``. Each forced track is displayed as a row in the table.

    .. raw:: html

        <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

  - **Global ID:** The global cell ID associated with the forced track. For divide forced tracks, the global cell ID of the parent cell is displayed.
  - **Type:** The type of forced track: start, link, end, divide.
  - **View Button:** Focuses the viewer on the cell for the selected forced track.
  - **Local IDs:** The local cell IDs associated with the forced track.
  - **Remove Button:** Removes the forced track.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Start Track Button:** Displays a ``napari`` points layer named ``start track``. Points can be placed on any number of cells to force new tracks to start at those cells in the selected timepoints. Press the ``Enter`` key to register the start forced tracks.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Link Track Button:** Displays a ``napari`` points layer named ``link track``. Points can be placed on only one cell in any number of consecutive timepoints to force the cell tracks to be linked. Press the ``Enter`` key to register the linked tracks.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **End Track Button:** Displays a ``napari`` points layer named ``end track``. Points can be placed on any number of cells to force tracks to end at those cells in the selected timepoints. Press the ``Enter`` key to register the ended tracks.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->


- **Divide Track Button:** Displays a ``napari`` points layer named ``divide track``. To specify a track to divide, place a point on the dividing cell at its final timepoint, and one point on each of the daughter cells in the subsequent timepoint. Press the ``Enter`` key to register the divided tracks.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

.. Note:: After any type of forced track is created or removed, the tracking is recomputed automatically for the affected timepoints.



Tracking Corrector
^^^^^^^^^^^^^^^^^^

The tracking corrector is a semi-automated tool for correcting tracking errors. It highlights potential tracking errors and allows you to manually correct them. To use the tracking corrector, click the ``Tracking Corrector`` button to open the tracking corrector window.


.. image:: _static/tracking/tracking_corrector_gui.png
   :alt: tracking corrector gui
   :width: 75%
   :align: center

.. raw:: html

 <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

- **Activate Tracking Corrector Button:** Activates the tracking corrector.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->


- **Timepoint Selector:** Selects the active timepoint to correct.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **Cell Selected Text Box:** Displays the local and global cell IDs for a selected cell to correct. A cell can be selected by ``double-left-clicking`` it in the active timepoint.

.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->

- **# Potential Tracking Errors Text Box:** Displays the number of potential tracking errors for the active timepoint. A tracking error is counted for each cell whose track starts or ends in the active timepoint.



.. raw:: html

    <div style="margin-top:15px;"></div>  <!-- Adds vertical space -->


- **Error Type Selector:** Selects which errors to display: all, start, or end. An error type of ``start`` highlights cells whose track begins in the active timepoint, ``end`` highlights cells whose track ends in the active timepoint, and ``all`` highlights any cells whose track starts or ends in the active timepoint.

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->


**Activating the Tracking Corrector**

To activate the tracking corrector, click the ``Activate Tracking Corrector`` button. This will turn the button red and change its label to ``Deactivate Tracking Corrector``, indicating that the tracking corrector is activated. Clicking the button again while the tracking corrector is active will deactivate the tracking corrector. For the active timepoint specified in the ``Timepoint Selector``, cells with potential tracking errors are highlighted in a new ``napari`` layer named ``tracking corrector``. Cells are considered to have potential tracking errors if they begin or end in the active timepoint. The number of potential tracking errors in the active timepoint is displayed in the ``# Potential Tracking Errors Text Box``. The ``Error Type Selector`` can be used to control whether tracks that start, end, or both in the active timepoint are highlighted. Tracks that start in the active timepoint are highlighted green, tracks that end in the active timepoint are highlighted red, and tracks that exist only in a single timepoint (which is the active timepoint) are highlighted yellow.


**Correcting Tracks with the Tracking Corrector**

To correct a track, ``double-left-click`` a highlighted cell in the active timepoint. If a green cell is selected, the viewer will automatically transition to the timepoint before the active timepoint and highlight, in random colors, potential cells to link to the original cell’s track. If a red cell is selected, the viewer will automatically transition to the timepoint after the active timepoint and highlight, in random colors, potential cells to link to. If a yellow cell is selected, potential cells to link to will be highlighted in random colors in both the previous and next timepoints; however, the viewer will automatically transition to the next timepoint. Once a cell is selected, the ``Cell Selected Text Box`` will display the global and local IDs of the selected cell. To correct the track for the selected cell, ``double-left-click`` on one of the randomly colored cells in the previous or next timepoint. This will automatically create a link forced track between the originally selected cell and the cell just clicked. If you do not wish to link the selected cell to any of the randomly colored highlighted cells, ``double-right-click`` anywhere in the viewer to clear the selected cell.

.. image:: _static/tracking/tracking_corrector.png
   :alt: tracking corrector
   :width: 100%
   :align: center

.. raw:: html

 <div style="margin-top:25px;"></div>  <!-- Adds vertical space --> 


