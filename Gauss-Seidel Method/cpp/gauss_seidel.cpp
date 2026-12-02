
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <vector>

using namespace std;


struct OrderedSystem {
    vector<int> perm;                 // perm[newPosition] = originalRow
    vector<vector<double>> a;
    vector<double> b;
    bool changed = false;
};

OrderedSystem orderRows(const vector<vector<double>>& a, const vector<double>& b) {
    int n = static_cast<int>(a.size());
    vector<int> rowOrder(n);
    vector<double> rowMax(n, 0.0);

    for (int i = 0; i < n; ++i) {
        rowOrder[i] = i;
        for (int j = 0; j < n; ++j)
            rowMax[i] = max(rowMax[i], fabs(a[i][j]));
    }

    sort(rowOrder.begin(), rowOrder.end(), [&](int r1, int r2) {
        if (rowMax[r1] != rowMax[r2]) return rowMax[r1] > rowMax[r2];
        return r1 < r2;
    });

    vector<bool> used(n, false);
    vector<int> perm(n, -1);

    for (int row : rowOrder) {
        int bestCol = -1;
        double bestVal = -1.0;
        for (int c = 0; c < n; ++c) {
            if (used[c]) continue;
            double val = fabs(a[row][c]);
            if (val > bestVal) {
                bestVal = val;
                bestCol = c;
            }
        }
        perm[bestCol] = row;
        used[bestCol] = true;
    }

    OrderedSystem result;
    result.perm = perm;
    result.a.assign(n, vector<double>(n));
    result.b.assign(n, 0.0);

    for (int pos = 0; pos < n; ++pos) {
        result.a[pos] = a[perm[pos]];
        result.b[pos] = b[perm[pos]];
        if (perm[pos] != pos) result.changed = true;
    }
    return result;
}

int main() {
    cout << "Gauss-Seidel method for A x = b\n";
    cout << "----------------------------------------\n";

    int n;
    cout << "Number of equations (n): ";
    if (!(cin >> n) || n <= 0) {
        cerr << "Invalid size.\n";
        return 1;
    }

    vector<vector<double>> a(n, vector<double>(n));
    vector<double> b(n), x(n), xOld(n);

    cout << "Enter matrix A (" << n << " x " << n << ") row by row:\n";
    for (int i = 0; i < n; ++i)
        for (int j = 0; j < n; ++j)
            cin >> a[i][j];

    cout << "Enter vector b (" << n << " values):\n";
    for (int i = 0; i < n; ++i)
        cin >> b[i];

    cout << "Enter initial guess x(0) (" << n << " values):\n";
    for (int i = 0; i < n; ++i)
        cin >> x[i];

    double eps;
    int maxIterations;
    cout << "Tolerance (eps): ";
    cin >> eps;
    cout << "Maximum iterations: ";
    cin >> maxIterations;

    //sorting
    OrderedSystem ordered = orderRows(a, b);
    a = ordered.a;
    b = ordered.b;

    cout << fixed << setprecision(6);
    cout << "\nPreprocessing - ordering rows (largest |a_ij| of each row on the diagonal):\n";
    cout << "New row order (original row numbers):";
    for (int pos = 0; pos < n; ++pos) cout << " " << ordered.perm[pos] + 1;
    cout << "\n" << (ordered.changed ? "(rows were reordered)" : "(already ordered)") << "\n";
    cout << "Ordered augmented matrix [A | b]:\n";
    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < n; ++j)
            cout << setw(12) << a[i][j];
        cout << "   |" << setw(12) << b[i] << "\n";
    }

    cout << fixed << setprecision(10);

    // X^(0)
    cout << "\nIteration   0:";
    for (int i = 0; i < n; ++i)
        cout << "   x" << i + 1 << " = " << x[i];
    cout << "\n";

    bool converged = false;
    int k = 0;

    for (k = 1; k <= maxIterations; ++k) {
        xOld = x;  // نگهداری X^(k-1)

        for (int i = 0; i < n; ++i) {
            if (fabs(a[i][i]) < 1e-15) {
                cerr << "\nError: after ordering, diagonal element at position "
                     << i + 1 << " (original row " << ordered.perm[i] + 1
                     << ") is zero; division is impossible.\n";
                return 2;
            }

            double sum = b[i];
            for (int j = 0; j < n; ++j) {
                if (j < i)
                    sum -= a[i][j] * x[j];      //  X^(k)
                else if (j > i)
                    sum -= a[i][j] * xOld[j];   //  X^(k-1)
            }
            x[i] = sum / a[i][i];
        }

    
        double error = 0.0;
        for (int i = 0; i < n; ++i)
            error = max(error, fabs(x[i] - xOld[i]));

        cout << "Iteration " << setw(3) << k << ":";
        for (int i = 0; i < n; ++i)
            cout << "   x" << i + 1 << " = " << setw(15) << x[i];
        cout << "   |  error = " << scientific << setprecision(6) << error
             << fixed << setprecision(10) << "\n";

        if (error <= eps) {
            converged = true;
            break;
        }
    }

    cout << "----------------------------------------\n";
    if (converged)
        cout << "Converged after " << k << " iteration(s).\n";
    else
        cout << "Did NOT reach the tolerance within " << maxIterations
             << " iteration(s).\n";

    cout << "\nApproximate solution:\n";
    for (int i = 0; i < n; ++i)
        cout << "   x" << i + 1 << " = " << x[i] << "\n";


    double residual = 0.0;
    for (int i = 0; i < n; ++i) {
        double sum = b[i];
        for (int j = 0; j < n; ++j)
            sum -= a[i][j] * x[j];
        residual = max(residual, fabs(sum));
    }
    cout << "\nResidual ||b - A x||_inf = " << scientific << setprecision(6)
         << residual << "\n";

    return converged ? 0 : 3;
}
