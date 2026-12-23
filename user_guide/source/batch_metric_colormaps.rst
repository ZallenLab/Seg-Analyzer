Batch Metric Colormaps
======================

The ``Batch Metric Colormaps Widget`` provides tools to export metric colormap visualizations in batches.


GUI
---

Below is the graphical user interface for the ``Batch Metric Colormaps Widget``.

.. image:: _static/batch_metric_colormaps/gui.png
   :alt: batch metric colormaps gui
   :width: 100%
   :align: center

.. raw:: html

    <div style="margin-top:25px;"></div>  <!-- Adds vertical space -->

- **Datasets Selector:** Specifies the datasets used to compute metric colormaps. One or more loaded datasets can be selected.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Collections Selector:** Specifies the collections used to compute metric colormaps. Only collections common to all datasets selected in the ``Datasets Selector`` can be selected.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Metric Selector:** Specifies the metric to add to the ``Metric Colormaps Table``.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Add Metric Button:** Adds the metric specified in the ``Metric Selector`` to the ``Metric Colormaps Table``.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->


- **Metric Colormaps Table:** The ``Metric Colormaps Table`` contains a row for each metric colormap to be exported.

    .. raw:: html

        <div style="margin-top:10px;"></div>  <!-- Adds vertical space -->

  - **Metric Text Box:** Indicates the metric.
  - **Metric Type Text Box:** Indicates the metric type.
  - **Colormap Dropdown Menu:** Specifies the colormap.
  - **Colormap Limit Type Dropdown Menu:** Specifies the colormap limit type. If ``percentile`` is selected, then the numbers specified in the ``Colormap Limit Text Boxes`` will be in percentile values. If ``value`` is selected, then the numbers specified in the ``Colormap Limit Text Boxes`` will be in metric values.
  - **Colormap Limit Text Boxes:** Specifies the minimum and maximum limits for the colormap.
  - **Colormap Opacity:** Specifies the opacity of the metric colormap layer in the exported visualizations, from 0 to 1 (default 0.3).
  - **Raw Opacity:** Specifies the opacity of the ``raw`` image layer in the exported visualizations, from 0 to 1 (default 1).
  - **Metric Configs Button:** Allows the user to modify metric configurations.
  - **Delete Button:** Deletes the metric colormap from the ``Metric Colormaps Table``.

.. raw:: html

    <div style="margin-top:20px;"></div>  <!-- Adds vertical space -->

- **Export Metric Colormap Visualizations Button:** Exports the metric colormaps specified in the ``Metric Colormaps Table``.



