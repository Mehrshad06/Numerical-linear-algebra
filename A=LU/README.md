# Crout LU Decomposition (A = LU)

A Python implementation and step-by-step visualizer for **Crout's LU factorization** ($A = LU$), where $L$ is a lower triangular matrix and $U$ is a unit upper triangular matrix.

## Structure

```text
A=LU/
├── main.py
└── outputs/
    ├── crout_lu_5x5_153617.gif
    ├── crout_lu_5x5_153625.gif
    ├── crout_lu_5x5_153639.pdf
    └── crout_lu_5x5_154548.pdf
```

## Usage

Run the script from inside the `A=LU` directory:

```bash
python main.py
```

The script performs Crout's $A = LU$ decomposition and exports the step-by-step visualizations to the `outputs/` folder as `.gif` and `.pdf` files.

## Sample Visualization

![Crout LU 5x5 Decomposition](outputs/crout_lu_5x5_153617.gif)