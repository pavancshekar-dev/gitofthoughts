# ReTreVal Memory

_Last updated: 2026-06-05 11:20:11_

## Insights
1. [MED] (v1, conf=0.50) When converting rectangular coordinates to polar coordinates, always determine the angle $\theta$ by identifying the specific quadrant or axis where the point lies, rather than relying solely on the ratio $y/x$, to ensure the result falls within the required interval $0 \le \theta < 2\pi$.
2. [MED] (v1, conf=0.50) When solving for a side length in a right triangle using a given trigonometric ratio, explicitly identify the side relative to the angle as either the opposite, adjacent, or hypotenuse to select the correct function definition.
3. [MED] (v1, conf=0.50) When matching a specific trigonometric equation to a graph, always verify that the derived phase shift parameter satisfies the problem's constraints, such as requiring the smallest positive value, by adjusting the argument using integer multiples of the period if necessary.
4. [MED] (v1, conf=0.50) To find the smallest constant $C$ satisfying the inequality for all vectors, compute the largest eigenvalue of the matrix product $A^T A$ and take its square root.
5. [MED] (v1, conf=0.50) When encountering an equation where the product of three tangents equals their sum, immediately recognize it as the condition for the numerator of the tangent sum identity to vanish, implying the sum of the angles is an integer multiple of $180^\circ$. Always verify that the denominator of the tangent sum formula is non-zero to ensure the solution is valid.
6. [MED] (v1, conf=0.50) When equating two scalar multiples of the same non-zero vector, isolate the variable by comparing only the scalar coefficients rather than solving the entire vector equation component-wise.
7. [MED] (v1, conf=0.50) When evaluating a parametric curve at a specific parameter value, systematically substitute that value into each coordinate equation independently and verify the arithmetic for both components before combining them into the final ordered pair.
8. [MED] (v1, conf=0.50) Always compute the greatest common divisor of the normal vector's components and divide them to ensure the final equation satisfies the condition that the coefficients are coprime integers.
9. [MED] (v1, conf=0.50) When evaluating double sums where the denominator depends on the sum of indices, reindex by grouping terms with a constant total index to reduce the problem to a single summation involving the count of valid index pairs.
10. [MED] (v1, conf=0.50) When evaluating alternating sums of consecutive integers with an even number of terms, group adjacent pairs to identify a constant difference, then multiply that difference by the total count of pairs.
11. [MED] (v1, conf=0.50) When encountering an equation of the form $A^3 + B^3 = (A+B)^3$, immediately simplify by expanding the right side to reveal that $3AB(A+B) = 0$, which reduces the problem to solving three simple linear factors.
12. [MED] (v1, conf=0.50) When dividing a polynomial $P(x)$ by a linear binomial $x+k$, strategically decompose the dividend into a difference of powers (like $x^n - k^n$) that is known to be divisible by the divisor, then isolate the remaining constant term to determine the quotient and remainder.
13. [MED] (v1, conf=0.50) When matching a derived domain to a piecewise inequality format like $x < a$ or $x > b$, carefully align the boundary points of your solution set with the constants $a$ and $b$ to ensure the intervals correspond exactly to the excluded values.
14. [MED] (v1, conf=0.50) When factoring polynomials with four terms, group them into pairs and factor out the greatest common factor from each pair to reveal a shared binomial factor. Finally, verify your result by multiplying the binomials to ensure they reconstruct the original expression.
15. [MED] (v1, conf=0.50) To efficiently decompose rational expressions into partial fractions, equate the numerators after combining terms and then substitute the roots of the denominator to directly solve for the unknown constants.
16. [MED] (v1, conf=0.50) When analyzing the parity of a composite function, determine the symmetry of the innermost layer first and then propagate the resulting parity outward, remembering that an even outer function forces the entire composition to be even regardless of the inner function's parity, while an odd outer function inverts the parity of the inner result.
17. [MED] (v1, conf=0.50) When deriving the equation of a hyperbola from its foci and constant difference, always verify the orientation by checking if the foci share a coordinate to determine whether the transverse axis is horizontal or vertical, ensuring the correct variable is positive in the standard form.
18. [MED] (v1, conf=0.50) When encountering algebraic expressions involving square roots of the form $\sqrt{1-u^2}$ where the variable is bounded between $-1$ and $1$, apply trigonometric substitution ($u = \sin \theta$) to transform the problem into a simpler trigonometric identity that is easier to maximize.
19. [MED] (v1, conf=0.50) When evaluating a rational function at multiple points, systematically substitute each value into the expression, simplify the resulting fractions to a common denominator, and then sum the numerators to ensure an accurate final result.
20. [MED] (v1, conf=0.50) Always simplify the final radical by factoring out the largest perfect square from the radicand to ensure the answer is in simplest form.
21. [MED] (v1, conf=0.50) When a known quantity represents a specific percentage of an unknown total, divide the known quantity by the decimal form of that percentage to find the whole. Always verify your result by multiplying the calculated total by the original percentage to ensure it returns the initial known value.
22. [MED] (v1, conf=0.50) When analyzing rational functions for asymptotes, always factor the denominator to find vertical asymptotes by ensuring the numerator is non-zero at those roots, and compare the degrees of the numerator and denominator to determine the horizontal asymptote.
23. [MED] (v1, conf=0.50) To determine the degree of an unknown polynomial factor in a product equation, equate the sum of the known factor's degree and the unknown degree to the degree of the resulting polynomial on the other side.
24. [MED] (v1, conf=0.50) When evaluating quadratic expressions of the form $x^2 + x + 1$ where $x$ is close to a round number, substitute $x$ with that round number minus a small integer to simplify the expansion and addition steps mentally. Always verify your result by grouping terms to form round numbers before performing the final addition.

## Successes
1. [MED] (v1, conf=0.50) When converting rectangular coordinates to polar coordinates, always determine the angle $\theta$ by identifying the specific quadrant or axis where the point lies, rather than relying solely on the ratio $y/x$, to ensure the result falls within the required interval $0 \le \theta < 2\pi$.
2. [MED] (v1, conf=0.50) When solving for a side length in a right triangle using a given trigonometric ratio, explicitly identify the side relative to the angle as either the opposite, adjacent, or hypotenuse to select the correct function definition.
3. [MED] (v1, conf=0.50) When matching a specific trigonometric equation to a graph, always verify that the derived phase shift parameter satisfies the problem's constraints, such as requiring the smallest positive value, by adjusting the argument using integer multiples of the period if necessary.
4. [MED] (v1, conf=0.50) To find the smallest constant $C$ satisfying the inequality for all vectors, compute the largest eigenvalue of the matrix product $A^T A$ and take its square root.
5. [MED] (v1, conf=0.50) When encountering an equation where the product of three tangents equals their sum, immediately recognize it as the condition for the numerator of the tangent sum identity to vanish, implying the sum of the angles is an integer multiple of $180^\circ$. Always verify that the denominator of the tangent sum formula is non-zero to ensure the solution is valid.
6. [MED] (v1, conf=0.50) When equating two scalar multiples of the same non-zero vector, isolate the variable by comparing only the scalar coefficients rather than solving the entire vector equation component-wise.
7. [MED] (v1, conf=0.50) When evaluating a parametric curve at a specific parameter value, systematically substitute that value into each coordinate equation independently and verify the arithmetic for both components before combining them into the final ordered pair.
8. [MED] (v1, conf=0.50) Always compute the greatest common divisor of the normal vector's components and divide them to ensure the final equation satisfies the condition that the coefficients are coprime integers.
9. [MED] (v1, conf=0.50) When evaluating double sums where the denominator depends on the sum of indices, reindex by grouping terms with a constant total index to reduce the problem to a single summation involving the count of valid index pairs.
10. [MED] (v1, conf=0.50) When evaluating alternating sums of consecutive integers with an even number of terms, group adjacent pairs to identify a constant difference, then multiply that difference by the total count of pairs.
11. [MED] (v1, conf=0.50) When encountering an equation of the form $A^3 + B^3 = (A+B)^3$, immediately simplify by expanding the right side to reveal that $3AB(A+B) = 0$, which reduces the problem to solving three simple linear factors.
12. [MED] (v1, conf=0.50) When dividing a polynomial $P(x)$ by a linear binomial $x+k$, strategically decompose the dividend into a difference of powers (like $x^n - k^n$) that is known to be divisible by the divisor, then isolate the remaining constant term to determine the quotient and remainder.
13. [MED] (v1, conf=0.50) When matching a derived domain to a piecewise inequality format like $x < a$ or $x > b$, carefully align the boundary points of your solution set with the constants $a$ and $b$ to ensure the intervals correspond exactly to the excluded values.
14. [MED] (v1, conf=0.50) When factoring polynomials with four terms, group them into pairs and factor out the greatest common factor from each pair to reveal a shared binomial factor. Finally, verify your result by multiplying the binomials to ensure they reconstruct the original expression.
15. [MED] (v1, conf=0.50) To efficiently decompose rational expressions into partial fractions, equate the numerators after combining terms and then substitute the roots of the denominator to directly solve for the unknown constants.
16. [MED] (v1, conf=0.50) When analyzing the parity of a composite function, determine the symmetry of the innermost layer first and then propagate the resulting parity outward, remembering that an even outer function forces the entire composition to be even regardless of the inner function's parity, while an odd outer function inverts the parity of the inner result.
17. [MED] (v1, conf=0.50) When deriving the equation of a hyperbola from its foci and constant difference, always verify the orientation by checking if the foci share a coordinate to determine whether the transverse axis is horizontal or vertical, ensuring the correct variable is positive in the standard form.
18. [MED] (v1, conf=0.50) When encountering algebraic expressions involving square roots of the form $\sqrt{1-u^2}$ where the variable is bounded between $-1$ and $1$, apply trigonometric substitution ($u = \sin \theta$) to transform the problem into a simpler trigonometric identity that is easier to maximize.
19. [MED] (v1, conf=0.50) When evaluating a rational function at multiple points, systematically substitute each value into the expression, simplify the resulting fractions to a common denominator, and then sum the numerators to ensure an accurate final result.
20. [MED] (v1, conf=0.50) Always simplify the final radical by factoring out the largest perfect square from the radicand to ensure the answer is in simplest form.
21. [MED] (v1, conf=0.50) When a known quantity represents a specific percentage of an unknown total, divide the known quantity by the decimal form of that percentage to find the whole. Always verify your result by multiplying the calculated total by the original percentage to ensure it returns the initial known value.
22. [MED] (v1, conf=0.50) When analyzing rational functions for asymptotes, always factor the denominator to find vertical asymptotes by ensuring the numerator is non-zero at those roots, and compare the degrees of the numerator and denominator to determine the horizontal asymptote.
23. [MED] (v1, conf=0.50) To determine the degree of an unknown polynomial factor in a product equation, equate the sum of the known factor's degree and the unknown degree to the degree of the resulting polynomial on the other side.
24. [MED] (v1, conf=0.50) When evaluating quadratic expressions of the form $x^2 + x + 1$ where $x$ is close to a round number, substitute $x$ with that round number minus a small integer to simplify the expansion and addition steps mentally. Always verify your result by grouping terms to form round numbers before performing the final addition.

## Failures to Avoid
1. [MED] (v1, conf=0.50) When determining the smallest $n$ such that all roots of a polynomial are $n^{\text{th}}$ roots of unity, do not assume $n$ equals the degree of the polynomial or the order of the associated cyclotomic factor; instead, calculate the least common multiple of the orders of the individual roots to ensure every root satisfies $z^n = 1$.
2. [MED] (v1, conf=0.50) When simplifying complex trigonometric fractions, always verify the sign of every term against the standard addition formulas ($\sin(A \pm B)$ and $\cos(A \pm B)$) before grouping, as a single sign error in the denominator can invert the final result.
3. [MED] (v1, conf=0.50) When maximizing an angle subtended by a moving point on a line from a fixed external point, avoid relying solely on geometric intuition about the "closest point"; instead, express the angle as the difference of two arctangent functions of the moving variable and differentiate to find the critical point.
4. [MED] (v1, conf=0.50) When using conjugate pairs to evaluate integer parts of powers involving sums of square roots, do not assume the resulting sequence is an integer solely because the product of the roots is an integer; you must verify that the sum of the roots is also rational to guarantee the entire sequence consists of integers.
5. [MED] (v1, conf=0.50) Do not assume that a polynomial $Q(x)$ being a function of $x^3$ implies its factors must also be functions of $x^3$; instead, verify divisibility by ensuring the remainder of the division is identically zero for all roots of the factor.
6. [MED] (v1, conf=0.50) When factoring polynomials via substitution, always rigorously verify that each resulting factor is irreducible over the integers, as some factors (like $x^4+4$) may appear prime initially but can be decomposed further using advanced techniques such as the Sophie Germain identity.
7. [MED] (v1, conf=0.50) When solving logarithmic equations by converting them to polynomial forms, always rigorously verify that the resulting roots satisfy the original domain constraints (positive arguments) and check for extraneous solutions introduced by the algebraic manipulation.
8. [MED] (v1, conf=0.50) When solving rational equations with multiple complex fractions, avoid immediately expanding polynomials or choosing arbitrary substitutions that obscure symmetry; instead, first analyze the spacing between the roots of the numerators and denominators to identify a center of symmetry that simplifies the structure.
9. [MED] (v1, conf=0.50) When solving systems involving conic sections, avoid assuming that the sum of distances from intersection points to an arbitrary point can be calculated by simple symmetry unless you have rigorously proven that the point is the geometric center of the configuration or that the points form a specific symmetric pattern relative to it.
10. [MED] (v1, conf=0.50) When determining the orientation of an ellipse from its equation, always compare the denominators of the standard form $\frac{x^2}{A} + \frac{y^2}{B} = 1$ to identify the major axis, as the larger denominator dictates whether the major axis is horizontal or vertical.
11. [MED] (v1, conf=0.50) When applying AM-GM to minimize an expression under a product constraint, do not apply the inequality directly to the given terms if their combined variable powers do not match the constraint's degree; instead, strategically split terms so that the product of the split parts eliminates all variables and yields a constant.
12. [MED] (v1, conf=0.50) When transforming rational equations into polynomial forms by multiplying by the variable, always verify that the resulting roots do not include values that make the original denominator zero, as these extraneous solutions must be excluded from the sum.
13. [MED] (v1, conf=0.50) When determining the range of a multivariable expression, avoid assuming the minimum occurs at the boundary of one variable (like $y \to 0$) without first verifying if an internal critical point yields a lower value.
14. [MED] (v1, conf=0.50) When optimizing a rational function where the numerator is linear and the denominator is a high-degree polynomial, avoid prematurely restricting variables to specific symmetric cases (like $y=-x$) without first verifying that the global maximum does not occur at a different relationship between the variables.
15. [MED] (v1, conf=0.50) When equating ratios across multiple scenarios, ensure that the variable representing the unknown quantity is consistently defined and that all algebraic manipulations preserve the equality of the proportional relationships before solving.
16. [MED] (v1, conf=0.50) When solving for an unknown interest rate in annuity problems, avoid assuming a simple linear relationship between total deposits and interest earned; instead, use iterative testing or a financial calculator to solve the non-linear equation derived from the future value formula.

## Best Paths
_None yet._

## Approach Reliability
_No approach data yet._

## Problem Type Performance
_No problem type data yet._

## Detailed Success Records
_No detailed success records yet._

## Detailed Failure Records
_No detailed failure records yet._

## Stats
- Total iterations: 0
- Active entries: 64 (+ 0 soft-deleted)
- Strategies: 24
- Successes: 24
- Failures: 16
- Detailed success records: 0
- Detailed failure records: 0

<!-- JSON_DATA_START -->
{
  "entries": [
    {
      "id": "3badeb72bf76b826",
      "content": "When converting rectangular coordinates to polar coordinates, always determine the angle $\\theta$ by identifying the specific quadrant or axis where the point lies, rather than relying solely on the ratio $y/x$, to ensure the result falls within the required interval $0 \\le \\theta < 2\\pi$.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.546093",
      "updated_at": "2026-06-05T11:20:11.546093",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_0"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "3badeb72bf76b826",
      "content": "When converting rectangular coordinates to polar coordinates, always determine the angle $\\theta$ by identifying the specific quadrant or axis where the point lies, rather than relying solely on the ratio $y/x$, to ensure the result falls within the required interval $0 \\le \\theta < 2\\pi$.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.546137",
      "updated_at": "2026-06-05T11:20:11.546137",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_0"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "539b93b6704bacd3",
      "content": "When solving for a side length in a right triangle using a given trigonometric ratio, explicitly identify the side relative to the angle as either the opposite, adjacent, or hypotenuse to select the correct function definition.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.546183",
      "updated_at": "2026-06-05T11:20:11.546183",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_14"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "539b93b6704bacd3",
      "content": "When solving for a side length in a right triangle using a given trigonometric ratio, explicitly identify the side relative to the angle as either the opposite, adjacent, or hypotenuse to select the correct function definition.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.546221",
      "updated_at": "2026-06-05T11:20:11.546221",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_14"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "33c3afecd144d7ea",
      "content": "When matching a specific trigonometric equation to a graph, always verify that the derived phase shift parameter satisfies the problem's constraints, such as requiring the smallest positive value, by adjusting the argument using integer multiples of the period if necessary.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.546278",
      "updated_at": "2026-06-05T11:20:11.546278",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_17"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "33c3afecd144d7ea",
      "content": "When matching a specific trigonometric equation to a graph, always verify that the derived phase shift parameter satisfies the problem's constraints, such as requiring the smallest positive value, by adjusting the argument using integer multiples of the period if necessary.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.546354",
      "updated_at": "2026-06-05T11:20:11.546354",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_17"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "9b4cc493ae56a8c4",
      "content": "When determining the smallest $n$ such that all roots of a polynomial are $n^{\\text{th}}$ roots of unity, do not assume $n$ equals the degree of the polynomial or the order of the associated cyclotomic factor; instead, calculate the least common multiple of the orders of the individual roots to ensure every root satisfies $z^n = 1$.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.546389",
      "updated_at": "2026-06-05T11:20:11.546389",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_46"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "8c51c364405e6ee2",
      "content": "To find the smallest constant $C$ satisfying the inequality for all vectors, compute the largest eigenvalue of the matrix product $A^T A$ and take its square root.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.546455",
      "updated_at": "2026-06-05T11:20:11.546455",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_62"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "8c51c364405e6ee2",
      "content": "To find the smallest constant $C$ satisfying the inequality for all vectors, compute the largest eigenvalue of the matrix product $A^T A$ and take its square root.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.546512",
      "updated_at": "2026-06-05T11:20:11.546512",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_62"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "39f7c70537a2e56d",
      "content": "When encountering an equation where the product of three tangents equals their sum, immediately recognize it as the condition for the numerator of the tangent sum identity to vanish, implying the sum of the angles is an integer multiple of $180^\\circ$. Always verify that the denominator of the tangent sum formula is non-zero to ensure the solution is valid.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.546598",
      "updated_at": "2026-06-05T11:20:11.546598",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_68"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "39f7c70537a2e56d",
      "content": "When encountering an equation where the product of three tangents equals their sum, immediately recognize it as the condition for the numerator of the tangent sum identity to vanish, implying the sum of the angles is an integer multiple of $180^\\circ$. Always verify that the denominator of the tangent sum formula is non-zero to ensure the solution is valid.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.546676",
      "updated_at": "2026-06-05T11:20:11.546676",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_68"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "a851b1853b860fd5",
      "content": "When equating two scalar multiples of the same non-zero vector, isolate the variable by comparing only the scalar coefficients rather than solving the entire vector equation component-wise.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.546767",
      "updated_at": "2026-06-05T11:20:11.546767",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_95"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "a851b1853b860fd5",
      "content": "When equating two scalar multiples of the same non-zero vector, isolate the variable by comparing only the scalar coefficients rather than solving the entire vector equation component-wise.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.546850",
      "updated_at": "2026-06-05T11:20:11.546850",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_95"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "b3f8c6cedf94fd99",
      "content": "When simplifying complex trigonometric fractions, always verify the sign of every term against the standard addition formulas ($\\sin(A \\pm B)$ and $\\cos(A \\pm B)$) before grouping, as a single sign error in the denominator can invert the final result.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.546894",
      "updated_at": "2026-06-05T11:20:11.546894",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_109"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "050de942fa8fbc33",
      "content": "When evaluating a parametric curve at a specific parameter value, systematically substitute that value into each coordinate equation independently and verify the arithmetic for both components before combining them into the final ordered pair.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.546998",
      "updated_at": "2026-06-05T11:20:11.546998",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_144"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "050de942fa8fbc33",
      "content": "When evaluating a parametric curve at a specific parameter value, systematically substitute that value into each coordinate equation independently and verify the arithmetic for both components before combining them into the final ordered pair.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.547094",
      "updated_at": "2026-06-05T11:20:11.547094",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_144"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "3f0311dc401635e9",
      "content": "When maximizing an angle subtended by a moving point on a line from a fixed external point, avoid relying solely on geometric intuition about the \"closest point\"; instead, express the angle as the difference of two arctangent functions of the moving variable and differentiate to find the critical point.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.547157",
      "updated_at": "2026-06-05T11:20:11.547157",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_156"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "1a6499086a5179d2",
      "content": "Always compute the greatest common divisor of the normal vector's components and divide them to ensure the final equation satisfies the condition that the coefficients are coprime integers.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.547272",
      "updated_at": "2026-06-05T11:20:11.547272",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_179"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "1a6499086a5179d2",
      "content": "Always compute the greatest common divisor of the normal vector's components and divide them to ensure the final equation satisfies the condition that the coefficients are coprime integers.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.547394",
      "updated_at": "2026-06-05T11:20:11.547394",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_179"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "872a322fe4c4a119",
      "content": "When evaluating double sums where the denominator depends on the sum of indices, reindex by grouping terms with a constant total index to reduce the problem to a single summation involving the count of valid index pairs.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.547523",
      "updated_at": "2026-06-05T11:20:11.547523",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_1"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "872a322fe4c4a119",
      "content": "When evaluating double sums where the denominator depends on the sum of indices, reindex by grouping terms with a constant total index to reduce the problem to a single summation involving the count of valid index pairs.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.547644",
      "updated_at": "2026-06-05T11:20:11.547644",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_1"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "07a40c4001acafc2",
      "content": "When evaluating alternating sums of consecutive integers with an even number of terms, group adjacent pairs to identify a constant difference, then multiply that difference by the total count of pairs.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.547777",
      "updated_at": "2026-06-05T11:20:11.547777",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_16"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "07a40c4001acafc2",
      "content": "When evaluating alternating sums of consecutive integers with an even number of terms, group adjacent pairs to identify a constant difference, then multiply that difference by the total count of pairs.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.547904",
      "updated_at": "2026-06-05T11:20:11.547904",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_16"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "f4de882be7b3bc2b",
      "content": "When using conjugate pairs to evaluate integer parts of powers involving sums of square roots, do not assume the resulting sequence is an integer solely because the product of the roots is an integer; you must verify that the sum of the roots is also rational to guarantee the entire sequence consists of integers.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.547998",
      "updated_at": "2026-06-05T11:20:11.547998",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_21"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "8f4e69749b527008",
      "content": "When encountering an equation of the form $A^3 + B^3 = (A+B)^3$, immediately simplify by expanding the right side to reveal that $3AB(A+B) = 0$, which reduces the problem to solving three simple linear factors.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.548151",
      "updated_at": "2026-06-05T11:20:11.548151",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_36"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "8f4e69749b527008",
      "content": "When encountering an equation of the form $A^3 + B^3 = (A+B)^3$, immediately simplify by expanding the right side to reveal that $3AB(A+B) = 0$, which reduces the problem to solving three simple linear factors.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.548312",
      "updated_at": "2026-06-05T11:20:11.548312",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_36"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "b4b15d7729fa8ff5",
      "content": "When dividing a polynomial $P(x)$ by a linear binomial $x+k$, strategically decompose the dividend into a difference of powers (like $x^n - k^n$) that is known to be divisible by the divisor, then isolate the remaining constant term to determine the quotient and remainder.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.548484",
      "updated_at": "2026-06-05T11:20:11.548484",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_51"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "b4b15d7729fa8ff5",
      "content": "When dividing a polynomial $P(x)$ by a linear binomial $x+k$, strategically decompose the dividend into a difference of powers (like $x^n - k^n$) that is known to be divisible by the divisor, then isolate the remaining constant term to determine the quotient and remainder.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.548649",
      "updated_at": "2026-06-05T11:20:11.548649",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_51"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "84f502869dd2595d",
      "content": "Do not assume that a polynomial $Q(x)$ being a function of $x^3$ implies its factors must also be functions of $x^3$; instead, verify divisibility by ensuring the remainder of the division is identically zero for all roots of the factor.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.548747",
      "updated_at": "2026-06-05T11:20:11.548747",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_60"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "a87180e23d4b7d5c",
      "content": "When factoring polynomials via substitution, always rigorously verify that each resulting factor is irreducible over the integers, as some factors (like $x^4+4$) may appear prime initially but can be decomposed further using advanced techniques such as the Sophie Germain identity.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.548855",
      "updated_at": "2026-06-05T11:20:11.548855",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_63"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "62b78d046f02d8ab",
      "content": "When matching a derived domain to a piecewise inequality format like $x < a$ or $x > b$, carefully align the boundary points of your solution set with the constants $a$ and $b$ to ensure the intervals correspond exactly to the excluded values.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.549042",
      "updated_at": "2026-06-05T11:20:11.549042",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_76"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "62b78d046f02d8ab",
      "content": "When matching a derived domain to a piecewise inequality format like $x < a$ or $x > b$, carefully align the boundary points of your solution set with the constants $a$ and $b$ to ensure the intervals correspond exactly to the excluded values.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.549219",
      "updated_at": "2026-06-05T11:20:11.549219",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_76"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "7d3d64ecd79d0207",
      "content": "When solving logarithmic equations by converting them to polynomial forms, always rigorously verify that the resulting roots satisfy the original domain constraints (positive arguments) and check for extraneous solutions introduced by the algebraic manipulation.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.549356",
      "updated_at": "2026-06-05T11:20:11.549356",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_80"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "650f81de4d64c985",
      "content": "When solving rational equations with multiple complex fractions, avoid immediately expanding polynomials or choosing arbitrary substitutions that obscure symmetry; instead, first analyze the spacing between the roots of the numerators and denominators to identify a center of symmetry that simplifies the structure.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.549496",
      "updated_at": "2026-06-05T11:20:11.549496",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_96"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "66576d4c4d4b713f",
      "content": "When factoring polynomials with four terms, group them into pairs and factor out the greatest common factor from each pair to reveal a shared binomial factor. Finally, verify your result by multiplying the binomials to ensure they reconstruct the original expression.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.549700",
      "updated_at": "2026-06-05T11:20:11.549700",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_102"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "66576d4c4d4b713f",
      "content": "When factoring polynomials with four terms, group them into pairs and factor out the greatest common factor from each pair to reveal a shared binomial factor. Finally, verify your result by multiplying the binomials to ensure they reconstruct the original expression.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.549900",
      "updated_at": "2026-06-05T11:20:11.549900",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_102"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "a6e42aae20302480",
      "content": "When solving systems involving conic sections, avoid assuming that the sum of distances from intersection points to an arbitrary point can be calculated by simple symmetry unless you have rigorously proven that the point is the geometric center of the configuration or that the points form a specific symmetric pattern relative to it.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.550060",
      "updated_at": "2026-06-05T11:20:11.550060",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_104"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "01a3fc3f1cb21938",
      "content": "When determining the orientation of an ellipse from its equation, always compare the denominators of the standard form $\\frac{x^2}{A} + \\frac{y^2}{B} = 1$ to identify the major axis, as the larger denominator dictates whether the major axis is horizontal or vertical.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.550228",
      "updated_at": "2026-06-05T11:20:11.550228",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_108"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "abb8aff312843dc2",
      "content": "To efficiently decompose rational expressions into partial fractions, equate the numerators after combining terms and then substitute the roots of the denominator to directly solve for the unknown constants.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.550456",
      "updated_at": "2026-06-05T11:20:11.550456",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_114"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "abb8aff312843dc2",
      "content": "To efficiently decompose rational expressions into partial fractions, equate the numerators after combining terms and then substitute the roots of the denominator to directly solve for the unknown constants.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.550664",
      "updated_at": "2026-06-05T11:20:11.550664",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_114"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "0f3f8bed5e369a19",
      "content": "When analyzing the parity of a composite function, determine the symmetry of the innermost layer first and then propagate the resulting parity outward, remembering that an even outer function forces the entire composition to be even regardless of the inner function's parity, while an odd outer function inverts the parity of the inner result.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.550895",
      "updated_at": "2026-06-05T11:20:11.550895",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_120"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "0f3f8bed5e369a19",
      "content": "When analyzing the parity of a composite function, determine the symmetry of the innermost layer first and then propagate the resulting parity outward, remembering that an even outer function forces the entire composition to be even regardless of the inner function's parity, while an odd outer function inverts the parity of the inner result.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.551118",
      "updated_at": "2026-06-05T11:20:11.551118",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_120"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "e81f3964cabf2325",
      "content": "When deriving the equation of a hyperbola from its foci and constant difference, always verify the orientation by checking if the foci share a coordinate to determine whether the transverse axis is horizontal or vertical, ensuring the correct variable is positive in the standard form.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.551373",
      "updated_at": "2026-06-05T11:20:11.551373",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_134"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "e81f3964cabf2325",
      "content": "When deriving the equation of a hyperbola from its foci and constant difference, always verify the orientation by checking if the foci share a coordinate to determine whether the transverse axis is horizontal or vertical, ensuring the correct variable is positive in the standard form.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.551611",
      "updated_at": "2026-06-05T11:20:11.551611",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_134"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "c5f25480aeeea6e2",
      "content": "When encountering algebraic expressions involving square roots of the form $\\sqrt{1-u^2}$ where the variable is bounded between $-1$ and $1$, apply trigonometric substitution ($u = \\sin \\theta$) to transform the problem into a simpler trigonometric identity that is easier to maximize.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.551864",
      "updated_at": "2026-06-05T11:20:11.551864",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_139"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "c5f25480aeeea6e2",
      "content": "When encountering algebraic expressions involving square roots of the form $\\sqrt{1-u^2}$ where the variable is bounded between $-1$ and $1$, apply trigonometric substitution ($u = \\sin \\theta$) to transform the problem into a simpler trigonometric identity that is easier to maximize.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.552120",
      "updated_at": "2026-06-05T11:20:11.552120",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_139"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "eebdee1a788817f8",
      "content": "When applying AM-GM to minimize an expression under a product constraint, do not apply the inequality directly to the given terms if their combined variable powers do not match the constraint's degree; instead, strategically split terms so that the product of the split parts eliminates all variables and yields a constant.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.552333",
      "updated_at": "2026-06-05T11:20:11.552333",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_147"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "bad203b000dde790",
      "content": "When transforming rational equations into polynomial forms by multiplying by the variable, always verify that the resulting roots do not include values that make the original denominator zero, as these extraneous solutions must be excluded from the sum.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.552541",
      "updated_at": "2026-06-05T11:20:11.552541",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_157"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "9b76ab75d9044c22",
      "content": "When determining the range of a multivariable expression, avoid assuming the minimum occurs at the boundary of one variable (like $y \\to 0$) without first verifying if an internal critical point yields a lower value.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.552754",
      "updated_at": "2026-06-05T11:20:11.552754",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_184"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "1ec4489c26ebbdb7",
      "content": "When optimizing a rational function where the numerator is linear and the denominator is a high-degree polynomial, avoid prematurely restricting variables to specific symmetric cases (like $y=-x$) without first verifying that the global maximum does not occur at a different relationship between the variables.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.552982",
      "updated_at": "2026-06-05T11:20:11.552982",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_194"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "2411278d653805b0",
      "content": "When evaluating a rational function at multiple points, systematically substitute each value into the expression, simplify the resulting fractions to a common denominator, and then sum the numerators to ensure an accurate final result.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.553270",
      "updated_at": "2026-06-05T11:20:11.553270",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_2"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "2411278d653805b0",
      "content": "When evaluating a rational function at multiple points, systematically substitute each value into the expression, simplify the resulting fractions to a common denominator, and then sum the numerators to ensure an accurate final result.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.553557",
      "updated_at": "2026-06-05T11:20:11.553557",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_2"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "5bb73e67eeaeecd9",
      "content": "Always simplify the final radical by factoring out the largest perfect square from the radicand to ensure the answer is in simplest form.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.553840",
      "updated_at": "2026-06-05T11:20:11.553840",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_8"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "5bb73e67eeaeecd9",
      "content": "Always simplify the final radical by factoring out the largest perfect square from the radicand to ensure the answer is in simplest form.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.554113",
      "updated_at": "2026-06-05T11:20:11.554113",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_8"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "3dfdfc9b790f6d09",
      "content": "When equating ratios across multiple scenarios, ensure that the variable representing the unknown quantity is consistently defined and that all algebraic manipulations preserve the equality of the proportional relationships before solving.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.554377",
      "updated_at": "2026-06-05T11:20:11.554377",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_22"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "c149f93cefd381f2",
      "content": "When solving for an unknown interest rate in annuity problems, avoid assuming a simple linear relationship between total deposits and interest earned; instead, use iterative testing or a financial calculator to solve the non-linear equation derived from the future value formula.",
      "category": "failure",
      "created_at": "2026-06-05T11:20:11.554644",
      "updated_at": "2026-06-05T11:20:11.554644",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_24"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "2f8f3224a7d1a5a6",
      "content": "When a known quantity represents a specific percentage of an unknown total, divide the known quantity by the decimal form of that percentage to find the whole. Always verify your result by multiplying the calculated total by the original percentage to ensure it returns the initial known value.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.554960",
      "updated_at": "2026-06-05T11:20:11.554960",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_38"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "2f8f3224a7d1a5a6",
      "content": "When a known quantity represents a specific percentage of an unknown total, divide the known quantity by the decimal form of that percentage to find the whole. Always verify your result by multiplying the calculated total by the original percentage to ensure it returns the initial known value.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.555262",
      "updated_at": "2026-06-05T11:20:11.555262",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_38"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "904467e9edbfffec",
      "content": "When analyzing rational functions for asymptotes, always factor the denominator to find vertical asymptotes by ensuring the numerator is non-zero at those roots, and compare the degrees of the numerator and denominator to determine the horizontal asymptote.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.555588",
      "updated_at": "2026-06-05T11:20:11.555588",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_47"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "904467e9edbfffec",
      "content": "When analyzing rational functions for asymptotes, always factor the denominator to find vertical asymptotes by ensuring the numerator is non-zero at those roots, and compare the degrees of the numerator and denominator to determine the horizontal asymptote.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.555900",
      "updated_at": "2026-06-05T11:20:11.555900",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_47"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "5be98cb600a8e3fd",
      "content": "To determine the degree of an unknown polynomial factor in a product equation, equate the sum of the known factor's degree and the unknown degree to the degree of the resulting polynomial on the other side.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.556231",
      "updated_at": "2026-06-05T11:20:11.556231",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_55"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "5be98cb600a8e3fd",
      "content": "To determine the degree of an unknown polynomial factor in a product equation, equate the sum of the known factor's degree and the unknown degree to the degree of the resulting polynomial on the other side.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.556558",
      "updated_at": "2026-06-05T11:20:11.556558",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_55"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "cfd06915b3cafb56",
      "content": "When evaluating quadratic expressions of the form $x^2 + x + 1$ where $x$ is close to a round number, substitute $x$ with that round number minus a small integer to simplify the expansion and addition steps mentally. Always verify your result by grouping terms to form round numbers before performing the final addition.",
      "category": "insight",
      "created_at": "2026-06-05T11:20:11.556911",
      "updated_at": "2026-06-05T11:20:11.556911",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_58"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    },
    {
      "id": "cfd06915b3cafb56",
      "content": "When evaluating quadratic expressions of the form $x^2 + x + 1$ where $x$ is close to a round number, substitute $x$ with that round number minus a small integer to simplify the expansion and addition steps mentally. Always verify your result by grouping terms to form round numbers before performing the final addition.",
      "category": "success",
      "created_at": "2026-06-05T11:20:11.557258",
      "updated_at": "2026-06-05T11:20:11.557258",
      "version": 1,
      "confidence": 0.5,
      "hit_count": 1,
      "miss_count": 0,
      "gradients": [],
      "source_problems": [
        "math500_58"
      ],
      "domain": "general",
      "tags": [],
      "active": true
    }
  ],
  "best_paths": [],
  "iteration_count": 0,
  "failure_patterns": {},
  "success_patterns": {},
  "problem_type_performance": {},
  "approach_reliability": {},
  "failure_details": [],
  "success_details": []
}
<!-- JSON_DATA_END -->
