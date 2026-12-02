# Gauss–Seidel Linear System Solver

A local, dependency-free web app for solving linear systems `Ax = b` with the Gauss–Seidel iterative method. It reorders the equations automatically, shows every iteration and the full calculation of each step, and ships with a matching C++ implementation.

![Input panel](docs/input.png)

## Features

- Editable `n × n` matrix (`n = 2…20`), vector `b`, and initial guess `X(0)`.
- Accepts decimals, fractions such as `1/2`, and Persian digits.
- Automatic row ordering before iteration, so diagonal entries are non-zero and the largest coefficient of each row sits on the diagonal.
- Displays the reordered system and the new row order.
- Step-by-step table with 10-decimal precision and expandable details for every iteration.
- Stop criterion with ∞, 2, or 1 norm; convergence, divergence, and zero-diagonal detection.
- Step-by-step playback of iterations.
- Full-width, responsive layout, including mobile.
- One-click download of the C++ source.

## Screenshots

Desktop results, including the ordered matrix, status, solution, iteration table, and expanded step details:

![Results and step details](docs/results.png)

<!-- Mobile layout:

<img src="docs/mobile.png" width="270" alt="Mobile layout"> -->

## Quick start

No installation or build step is required.

```bash
# Option 1: simply open index.html in a browser

# Option 2: run a local server
python -m http.server 8000
# then open http://localhost:8000
```

## How to use

1. Choose the number of equations `n`.
2. Enter the coefficients of `A` and the right-hand side `b`; diagonal cells are highlighted.
3. Optionally change the initial guess `X(0)` (default is zero).
4. Set the tolerance `ε`, the maximum number of iterations, and the norm.
5. Click **Calculate and show steps**.
6. Click any iteration row to open its detailed calculation.

If a diagonal entry is still zero after reordering, the app highlights the problematic cell and stops. For guaranteed convergence, the matrix should be strictly diagonally dominant.

## Algorithm

### 1. Row ordering

Rows are rearranged so that each diagonal position receives the largest-magnitude coefficient of its row:

- Rows are ranked by their largest absolute coefficient.
- For each diagonal position, the algorithm assigns the remaining row/column pair with the largest absolute value.
- Only rows are permuted; columns stay fixed, so the unknown order and the solution vector remain valid.

### 2. Equation rewriting

Each equation expresses one unknown in terms of the others:

```text
x_i = ( b_i - Σ_{j≠i} a_ij x_j ) / a_ii
```

### 3. Gauss–Seidel iteration

New values are used immediately within the same iteration:

```text
x_i^(k) = ( b_i
            - Σ_{j<i} a_ij x_j^(k)
            - Σ_{j>i} a_ij x_j^(k-1) ) / a_ii
```

### 4. Stopping criterion

After each iteration, the method stops when:

```text
‖X^(k) − X^(k-1)‖ ≤ ε
```

using the selected norm (∞, 2, or 1).

## C++ implementation

The C++ version uses exactly the same logic: row ordering, Gauss–Seidel update, infinity norm, and stopping rule.

```bash
cd cpp
g++ -std=c++17 -O2 gauss_seidel.cpp -o gauss_seidel
./gauss_seidel < sample_input.txt
```

On Windows: `gauss_seidel.exe < sample_input.txt`

### Input format

```text
n
a11 a12 ... a1n
...
an1 an2 ... ann
b1 ... bn
x0_1 ... x0_n
eps
maxIterations
```

A ready-to-run example is provided in `cpp/sample_input.txt`. It deliberately starts with poorly ordered rows to demonstrate the reordering step.

> The C++ program is a standalone deliverable and is not executed by the web page; the site runs a JavaScript twin of the same core. Both produce identical output for the same input.

## Project structure

```text
.
├── index.html
├── css/styles.css
├── js/
│   ├── gauss-seidel.js   # core: ordering, iteration, norms
│   └── app.js            # UI, validation, rendering
├── cpp/
│   ├── gauss_seidel.cpp
│   └── sample_input.txt
├── docs/                 # screenshots used in this README
└── assets/fonts/         # local Vazirmatn font files
```

## Notes

- Large systems scroll horizontally where necessary, with a sticky iteration column.
- Very small or very large numbers are displayed in scientific notation.
- The UI supports up to `20 × 20`; the JavaScript core and the C++ program have no hard `n` limit.
