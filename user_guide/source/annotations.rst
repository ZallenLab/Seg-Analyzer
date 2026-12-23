Annotations
===========

The ``Annotations Widget`` provides tools for adding annotations to the data, which can be used for maintaining dataset-specific notes, enhancing visualizations, and for defining reference shapes for measurements.


.. image:: _static/annotations/annotations_example.png
   :alt: annotations example
   :width: 100%
   :align: center

.. raw:: html

    <div style="margin-top:50px;"></div>  <!-- Adds vertical space -->

GUI
---

Below is the graphical user interface for the ``Annotations Widget``.

.. image:: _static/annotations/gui.png
   :alt: annotations gui
   :width: 100%
   :align: center

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->


- **Annotations Table:** The ``Annotations Table`` contains a row for every annotation.

    .. raw:: html

        <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

  - **View Checkbox:** Toggles the visibility of the annotation in the viewer.
  - **Timepoints:** Displays the timepoints that the annotation exists in. This is not editable.
  - **Color Dropdown Menu:** Specifies the color of the annotation.
  - **Line Width Text Box:** Determines the line width of the annotation. After modifying the line width, you must press the ``Enter`` key for the change to be registered. 
  - **Rename Button:** Renames the annotation.
  - **Remove Button:** Deletes the annotation.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Display Annotations Layer Button:** Displays a layer in the viewer named ``annotations``.

Creating an Annotation
----------------------

To create a new annotation, press the ``Display Annotations Layer`` button. This will display a ``napari`` shapes layer named ``annotations``. Then use any of the shape tools to draw a shape. Once the shape is drawn, a dialog box will appear asking for the name of the annotation and the timepoints it should be present in. An example of the dialog box is shown below.

.. image:: _static/annotations/create_annotation_dialog.png
   :alt: annotations gui
   :width: 50%
   :align: center

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

After the annotation is created, it will be automatically displayed in the viewer. The position, size, and orientation of the annotation can be modified using the ``Select vertices`` and the ``Select shapes`` tools in the layer controls of the ``annotations`` layer. Any modifications to an annotation shape will be saved automatically.


Reference Annotations
---------------------

There are some metrics in Seg Analyzer that can be computed relative to a reference axis or a reference point. Any annotation that is created with the ``Add lines`` tool will be eligible to be used as a reference axis, and an axis perpendicular to each line annotation is also available, labeled with the annotation name followed by ``(⊥)``. The ``horizontal`` and ``vertical`` axes are always available as reference axes. Any annotation that is created with the ``Add ellipses`` tool will be eligible to be used as a reference point, located at the center of the ellipse. The center of the image, named ``center``, is always available as a reference point. Information about which metrics can be computed relative to a reference axis or a reference point can be found in the :doc:`metrics` section.

.. image:: _static/annotations/annotation_shape_tools.png
   :alt: annotations gui
   :width: 60%
   :align: center

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->



