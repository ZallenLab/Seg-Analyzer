Installation
============

Seg Analyzer is a ``napari`` plugin. The basic installation instructions below describe how to create a ``conda`` environment and install ``napari`` and the Seg Analyzer plugin in that environment.

.. WARNING:: Seg Analyzer has only been tested with the specific Python and library versions listed here. Using other versions may result in unexpected behavior.


1. Install ``conda`` on your computer. It is recommended to install version 25.9.1 or higher.

2. Open the ``Terminal`` application and create a ``conda`` environment with the following command. This will create a ``conda`` environment called ``seg-analyzer`` to manage all required Python libraries needed for Seg Analyzer.

.. code-block:: bash
   :class: centered-code

   conda create -n seg-analyzer python=3.11 pip

3. Activate the ``conda`` environment with the following command.

.. code-block:: bash
   :class: centered-code

   conda activate seg-analyzer


4. Install ``napari`` in the ``conda`` environment with the following command.

.. code-block:: bash
   :class: centered-code

   conda install -c conda-forge napari=0.6.6 pyqt


.. note::
   At this point you should be able to open ``napari`` by simply executing the command *napari* in ``Terminal`` with the ``seg-analyzer`` ``conda`` environment activated. If you are unable to do so, please see the ``napari`` installation page to troubleshoot.


5. Download the Seg Analyzer plugin source code from the following GitHub link, and place the directory in a known location on your computer.

.. list-table::
   :align: center
   :widths: auto

   * - `https://github.com/ZallenLab/Seg-Analyzer <https://github.com/ZallenLab/Seg-Analyzer>`_

6. In the ``Terminal`` window with the ``seg-analyzer`` ``conda`` environment activated, navigate to the downloaded ``seg-analyzer`` source code directory using the following command, replacing path_to_directory with the full path to the target directory.

.. code-block:: bash
   :class: centered-code

   cd path_to_directory


7. Execute the following command to install the Seg Analyzer plugin.

.. code-block:: bash
   :class: centered-code

   pip install -e .


8. To run Seg Analyzer, execute the following command in a ``Terminal`` window with the ``seg-analyzer`` ``conda`` environment activated.


.. code-block:: bash
   :class: centered-code

   napari --with seg-analyzer


.. raw:: html

    <div style="margin-top:35px;"></div>  <!-- Adds vertical space -->


.. _foundational_models:

********************************
Foundational Segmentation Models
********************************

Seg Analyzer offers support for utilizing various foundational models to perform binary segmentation. After completing the basic installation, you can install these foundational models by following the instructions below.

.. note::
   It is not necessary to install these foundational models if you are importing an existing binary segmentation or instance segmentation, or if you plan to use a pre-trained PyTorch deep learning model as described in the :doc:`segmentation` section.


Cellpose
--------

.. list-table::
   :align: center
   :widths: auto

   * - `Cellpose documentation <https://cellpose.readthedocs.io/en/latest/>`_


To use a ``Cellpose`` model to compute the binary segmentation, execute the following commands to install the proper libraries into your ``conda`` environment. The first command installs ``Cellpose``. The second command reinstalls a version of numpy that is compatible with Seg Analyzer, as installing ``Cellpose`` may automatically downgrade the numpy version.


.. code-block:: bash
   :class: centered-code

   pip install cellpose==3.0.11
   pip install -U numpy==2.2.6 --upgrade --force-reinstall --no-deps


.. raw:: html

    <div style="margin-top:35px;"></div>  <!-- Adds vertical space -->



µSAM
----

.. list-table::
   :align: center
   :widths: auto

   * - `µSAM documentation <https://computational-cell-analytics.github.io/micro-sam/micro_sam.html>`_


To use a ``µSAM`` model to compute the binary segmentation, execute the following commands to install the proper libraries into your ``conda`` environment. The first command installs ``µSAM``. The second command installs an additional model. The third command reinstalls a version of numpy that is compatible with Seg Analyzer, as installing ``µSAM`` may automatically downgrade the numpy version.


.. code-block:: bash
   :class: centered-code

   conda install -c conda-forge micro_sam
   pip install git+https://github.com/ChaoningZhang/MobileSAM.git
   pip install -U numpy==2.2.6 --upgrade --force-reinstall --no-deps


.. raw:: html

    <div style="margin-top:35px;"></div>  <!-- Adds vertical space -->

CellSAM
-------

.. list-table::
   :align: center
   :widths: auto

   * - `CellSAM documentation <https://cellsam.deepcell.org/>`_


To use a ``CellSAM`` model to compute the binary segmentation, you will first need to create a ``Deepcell`` account to generate an access token. You can do this using the link below.

.. list-table::
   :align: center
   :widths: auto

   * - `Create a Deepcell account <https://users.deepcell.org/login/?next=/create_new_access_token>`_



.. WARNING:: It is only possible to create a ``Deepcell`` account using a ``.edu`` email address. If you do not have access to a ``.edu`` email address, then you will not be able to use CellSAM models in Seg Analyzer.

After generating the token, execute the following command in ``Terminal`` to store your access token as an environment variable.

.. code-block:: bash
   :class: centered-code

   export DEEPCELL_ACCESS_TOKEN=<your-token>


Then execute the following command to install ``CellSAM`` into your ``conda`` environment.

.. code-block:: bash
   :class: centered-code

   pip install git+https://github.com/vanvalenlab/cellSAM.git





