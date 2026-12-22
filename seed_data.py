"""Seed realistic synthetic data for TRINIVEX BY STARKTECH.

Creates:
- 2 teacher accounts & 12 fictional student profiles (with realistic mastery archetypes)
- 5 subjects (Mathematics, Physics, Computer Science, Chemistry, Biology)
- 20 concepts (4 per subject) with concept-specific BKT parameters
- 40 conceptual misconceptions (2 per concept)
- 120 diagnostic MCQs (6 per concept: 2 easy, 2 medium, 2 hard) with
  distractor-to-misconception mappings and detailed worked explanations
- Historical assessments, responses processed through the real STARK BKT & LOKI
  rule engines, mastery progression timelines, and achievements.
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

from werkzeug.security import generate_password_hash

from database import get_db, init_db
from engines.stark_engine import BKTParams, StarkEngine
from engines.loki_engine import LokiEngine


SUBJECTS = [
    ("MATH", "Mathematics", "Algebra, calculus, probability, and linear structures.", "#38bdf8", "Calculator"),
    ("PHYS", "Physics", "Mechanics, electromagnetism, waves, and thermodynamics.", "#60a5fa", "Atom"),
    ("CS", "Computer Science", "Complexity, data structures, recursion, and OS fundamentals.", "#a78bfa", "Cpu"),
    ("CHEM", "Chemistry", "Stoichiometry, equilibrium, bonding, and thermodynamics.", "#f59e0b", "FlaskConical"),
    ("BIO", "Biology", "Genetics, cellular energetics, evolution, and enzymes.", "#34d399", "Dna"),
]

# (subject_code, concept_code, name, description, p_l0, p_t, p_g, p_s, prereq)
CONCEPTS = [
    # Mathematics (4)
    ("MATH", "MATH_QUAD", "Quadratic Equations", "Roots, discriminants, factoring, and vertex form.", 0.42, 0.16, 0.22, 0.10, None),
    ("MATH", "MATH_DERIV", "Derivatives & Chain Rule", "Rates of change, product/quotient and chain rules.", 0.34, 0.14, 0.20, 0.11, "MATH_QUAD"),
    ("MATH", "MATH_PROB", "Conditional Probability", "Bayes theorem, independence, and joint events.", 0.30, 0.13, 0.22, 0.12, None),
    ("MATH", "MATH_LINALG", "Linear Algebra & Matrices", "Determinants, eigenvalues, and matrix transformations.", 0.32, 0.14, 0.20, 0.10, "MATH_QUAD"),
    # Physics (4)
    ("PHYS", "PHYS_KINEM", "Kinematics", "Motion under constant acceleration, vectors, and graphs.", 0.40, 0.15, 0.22, 0.10, None),
    ("PHYS", "PHYS_NEWTON", "Newton's Laws & Forces", "Free-body diagrams, friction, and action-reaction pairs.", 0.36, 0.14, 0.22, 0.11, "PHYS_KINEM"),
    ("PHYS", "PHYS_CIRC", "Electric Circuits", "Ohm's law, series/parallel equivalence, and Kirchhoff rules.", 0.33, 0.15, 0.21, 0.10, None),
    ("PHYS", "PHYS_WAVE", "Waves & Optics", "Frequency, wavelength, interference, and Snell's law.", 0.35, 0.14, 0.22, 0.10, None),
    # Computer Science (4)
    ("CS", "CS_BIGO", "Algorithmic Complexity", "Asymptotic notation, time/space bounds, and loops.", 0.40, 0.16, 0.22, 0.09, None),
    ("CS", "CS_RECUR", "Recursion & Backtracking", "Base cases, call stack growth, and recurrence trees.", 0.32, 0.15, 0.20, 0.12, "CS_BIGO"),
    ("CS", "CS_DS", "Trees & Graphs", "BST invariants, traversals, BFS/DFS, and shortest paths.", 0.36, 0.15, 0.21, 0.10, "CS_RECUR"),
    ("CS", "CS_SQL", "Databases & SQL", "Joins, normalization, indexing, and transactions.", 0.38, 0.15, 0.22, 0.10, None),
    # Chemistry (4)
    ("CHEM", "CHEM_STOICH", "Stoichiometry & Moles", "Balancing equations, limiting reagents, and molar mass.", 0.37, 0.15, 0.22, 0.10, None),
    ("CHEM", "CHEM_EQUIL", "Chemical Equilibrium", "Equilibrium constant K, Q vs K, and Le Chatelier's principle.", 0.30, 0.13, 0.21, 0.11, "CHEM_STOICH"),
    ("CHEM", "CHEM_BOND", "Bonding & Polarity", "Hybridization, electronegativity, and molecular geometry.", 0.36, 0.15, 0.22, 0.10, None),
    ("CHEM", "CHEM_ACID", "Acids, Bases & pH", "Logarithmic pH scale, strong/weak acids, and buffers.", 0.34, 0.14, 0.21, 0.11, "CHEM_EQUIL"),
    # Biology (4)
    ("BIO", "BIO_GEN", "Mendelian Genetics", "Alleles, dominance, Punnett squares, and segregation.", 0.42, 0.16, 0.23, 0.09, None),
    ("BIO", "BIO_CELL", "Cellular Respiration", "Glycolysis, Krebs cycle, ETC, and ATP yield.", 0.34, 0.14, 0.21, 0.10, None),
    ("BIO", "BIO_ENZ", "Enzyme Kinetics", "Active sites, inhibition types, and activation energy.", 0.36, 0.15, 0.22, 0.10, None),
    ("BIO", "BIO_DNA", "DNA Replication & Expression", "Transcription, translation, antiparallel strands, and codons.", 0.38, 0.15, 0.22, 0.10, "BIO_GEN"),
]

# 2 misconceptions per concept = 40 misconceptions
# (concept_code, code, title, category, description, why_it_happens, corrective_tip, severity_base)
MISCONCEPTIONS = [
    ("MATH_QUAD", "M_QUAD_SIGN", "Sign Flip in Quadratic Formula", "Sign Error", "Reversing the sign of -b or dropping +/- before the square root.", "Students often plug b directly without negating it or only evaluate the positive branch.", "Write a, b, c with signs explicitly first, then substitute into (-b +/- sqrt(b^2 - 4ac)) / 2a.", 0.78),
    ("MATH_QUAD", "M_QUAD_DISC", "Discriminant Misinterpretation", "Conceptual Inversion", "Confusing what D < 0, D = 0, and D > 0 imply about real roots.", "Treating D = 0 as 'no roots' instead of one repeated real root.", "Link D directly to the parabola touching the x-axis: >0 crosses twice, =0 tangent once, <0 never touches.", 0.72),
    ("MATH_DERIV", "M_DERIV_CHAIN", "Omitted Inner Derivative", "Rule Omission", "Differentiating the outer function while forgetting to multiply by the inner derivative.", "Rushing composite functions like sin(3x) and writing cos(3x) only.", "Box the inside function u first, differentiate outer(u), and always tack on du/dx.", 0.84),
    ("MATH_DERIV", "M_DERIV_PROD", "Linear Product Differentiation", "Formula Misapplication", "Assuming (f*g)' = f' * g' instead of using the product rule.", "Over-generalizing linearity from sums (f+g)' = f' + g' to products.", "Practice with f(x)=x and g(x)=x: (x^2)'=2x, not 1*1=1.", 0.79),
    ("MATH_PROB", "M_PROB_BASE", "Base-Rate Neglect", "Probability Fallacy", "Confusing P(A|B) with P(B|A) by ignoring the prior prevalence of A.", "Treating test sensitivity as the probability of having the condition given a positive test.", "Always draw a 2x2 frequency tree of 1,000 cases before computing conditional odds.", 0.86),
    ("MATH_PROB", "M_PROB_INDEP", "Mutual Exclusivity vs Independence", "Boundary Confusion", "Assuming disjoint events are independent or multiplying non-independent probabilities.", "Mixing up 'cannot happen together' (P(A∩B)=0) with 'do not affect each other' (P(A∩B)=P(A)P(B)).", "Remember: non-empty disjoint events are strongly dependent — knowing A occurred guarantees B did not.", 0.74),
    ("MATH_LINALG", "M_LIN_COMM", "Assuming Matrix Commutativity", "Algebraic Overgeneralization", "Treating AB as always equal to BA.", "Carrying scalar multiplication intuition directly into linear transformations.", "Test with 90° rotation and x-reflection; order changes the resulting vector.", 0.70),
    ("MATH_LINALG", "M_LIN_DET", "Determinant Sign or Addition Error", "Formula Misapplication", "Computing ad + bc or assuming det(A+B) = det(A) + det(B).", "Confusing determinant scaling with linear trace addition.", "Use det([[a,b],[c,d]]) = ad - bc as signed area scaling factor.", 0.76),

    ("PHYS_KINEM", "M_KIN_VELACC", "Zero Velocity Implies Zero Acceleration", "Conceptual Inversion", "Believing acceleration vanishes at the highest point of a projectile.", "Equating instantaneous rest with absence of net force or changing velocity.", "Check velocity just before and just after the peak: it flips from + to -, so gravity is still -g.", 0.80),
    ("PHYS_KINEM", "M_KIN_SLOPE", "Graph Slope vs Area Confusion", "Representation Error", "Taking slope of a v-t graph to get displacement instead of area.", "Mixing up derivative (slope) and integral (area) across x-t, v-t, and a-t graphs.", "Use units: m/s * s = m (area), while (m/s) / s = m/s^2 (slope).", 0.73),
    ("PHYS_NEWTON", "M_NEW_ACTION", "Action-Reaction Cancellation", "Conceptual Inversion", "Thinking Newton's 3rd-law pairs act on the same object and cancel out.", "Forgetting forces in an action-reaction pair always act on two different bodies.", "Label every force as F_(A on B); its pair is F_(B on A), on the other diagram.", 0.82),
    ("PHYS_NEWTON", "M_NEW_FORCE", "Motion Requires Net Force", "Aristotelian Intuition", "Assuming constant velocity requires a continuous forward force.", "Daily friction hides inertia, making motion seem to decay without pushing.", "Draw all resistive forces; when F_net = 0, acceleration is 0 and velocity stays constant.", 0.77),
    ("PHYS_CIRC", "M_CIRC_PARA", "Parallel Resistance Summation", "Formula Misapplication", "Adding parallel resistors directly (R1+R2) instead of reciprocals.", "Expecting more components to always increase total resistance.", "Think of lanes on a highway: adding a parallel lane lowers total resistance.", 0.83),
    ("PHYS_CIRC", "M_CIRC_CURR", "Current 'Used Up' Across Resistors", "Conservation Error", "Assuming electric current decreases after passing through a resistor.", "Confusing energy dissipation (voltage drop) with charge flow rate (current).", "In a single series loop, charge cannot pile up; current is identical everywhere.", 0.76),
    ("PHYS_WAVE", "M_WAVE_FREQ", "Frequency Changes Across Media", "Boundary Confusion", "Thinking wave frequency shifts during refraction while speed stays fixed.", "Applying v = f*λ with λ held constant instead of f held constant.", "The source fixes frequency; entering a slower medium lowers both speed v and wavelength λ.", 0.75),
    ("PHYS_WAVE", "M_WAVE_INTERF", "Destructive Interference Energy Loss", "Conservation Error", "Assuming waves vanish permanently after canceling at a node.", "Viewing interference as permanent collision rather than temporary superposition.", "Waves pass right through each other; energy shifts to constructive regions (antinodes).", 0.68),

    ("CS_BIGO", "M_BIGO_LOOP", "Nested Loop Linearization", "Complexity Error", "Counting sequential loops as multiplicative or nested loops as additive.", "Misapplying O(n + n) vs O(n * n) growth rules.", "Multiply complexities only when an inner loop executes per iteration of the outer loop.", 0.74),
    ("CS_BIGO", "M_BIGO_DROP", "Keeping Constant Factors", "Notation Confusion", "Choosing O(2n) or failing to recognize logarithmic halving loops.", "Treating Big-O as exact operation count rather than asymptotic growth rate.", "Divide loop updates by 2 -> log2(n); always drop constants and lower-order terms.", 0.69),
    ("CS_RECUR", "M_REC_BASE", "Missing or Unreachable Base Case", "Control Flow Error", "Assuming recursion stops automatically when inputs become zero or empty.", "Tracing only the recursive step without verifying base-case convergence.", "Always write the termination condition first and prove each call strictly shrinks toward it.", 0.81),
    ("CS_RECUR", "M_REC_STACK", "Ignoring Call-Stack Space", "Memory Oversight", "Estimating space complexity of recursion as O(1) without extra arrays.", "Focusing only on heap allocations while forgetting stack frames.", "Count maximum active recursion depth: each frame occupies stack memory.", 0.77),
    ("CS_DS", "M_DS_BST", "Local-Only BST Check", "Invariant Oversight", "Verifying only parent-child ordering instead of ancestor min/max bounds.", "Missing violations deeper in a subtree (e.g., node > root inside left subtree).", "Pass valid (low, high) ranges down recursively during BST validation.", 0.80),
    ("CS_DS", "M_DS_BFS", "DFS Used for Unweighted Shortest Path", "Algorithm Selection", "Using DFS expecting minimum edge count in an unweighted graph.", "Confusing graph reachability with level-by-level shortest path discovery.", "BFS expands in concentric hop layers, guaranteeing the shortest unweighted path.", 0.75),
    ("CS_SQL", "M_SQL_WHERE", "Filtering Aggregates in WHERE", "Syntax/Phase Error", "Placing aggregate functions like COUNT(*) inside WHERE instead of HAVING.", "Forgetting SQL logical execution order: WHERE filters rows before GROUP BY.", "Use WHERE for row filters, GROUP BY to aggregate, and HAVING for group filters.", 0.78),
    ("CS_SQL", "M_SQL_JOIN", "INNER vs LEFT JOIN Row Loss", "Set Logic Error", "Assuming LEFT JOIN removes unmatched rows or behaves like CROSS JOIN.", "Not visualizing null-padded preservation of the left table.", "Draw a Venn diagram: LEFT JOIN keeps every left row, filling unmatched right columns with NULL.", 0.72),

    ("CHEM_STOICH", "M_STO_MASS", "Direct Mass Comparison for Limiting Reagent", "Unit Conversion Error", "Picking the smaller mass in grams as the limiting reagent instead of moles.", "Ignoring differing molar masses and stoichiometric coefficients.", "Convert grams -> moles, then divide by the balanced equation coefficient before comparing.", 0.83),
    ("CHEM_STOICH", "M_STO_COEFF", "Changing Subscripts to Balance", "Conservation Error", "Modifying chemical subscripts (e.g. H2O2) instead of stoichiometric coefficients.", "Forgetting subscripts define chemical identity while coefficients scale quantities.", "Lock molecular formulas in boxes and only edit numbers placed in front of molecules.", 0.74),
    ("CHEM_EQUIL", "M_EQ_RATE", "Equal Concentrations at Equilibrium", "Conceptual Inversion", "Thinking equilibrium means [reactants] = [products] rather than equal rates.", "Equating dynamic balance with identical amounts on both sides.", "At equilibrium, forward rate = reverse rate; concentrations stay constant, rarely equal.", 0.81),
    ("CHEM_EQUIL", "M_EQ_SOLID", "Including Solids/Liquids in K Expression", "Rule Omission", "Adding pure solids (s) or pure liquids (l) into Kc or Q expressions.", "Mechanically putting every species from the balanced equation into the fraction.", "Only include aqueous (aq) and gaseous (g) species whose concentration/activity varies.", 0.76),
    ("CHEM_BOND", "M_BOND_POL", "Polar Bonds Imply Polar Molecule", "Symmetry Oversight", "Labeling CO2 or CCl4 polar simply because they contain polar bonds.", "Evaluating individual bond dipoles without summing 3D vector geometry.", "Check VSEPR symmetry: symmetric opposing dipoles cancel to a nonpolar molecule.", 0.79),
    ("CHEM_BOND", "M_BOND_ION", "Electrons Shared in Ionic Bonds", "Boundary Confusion", "Describing ionic bonding as equal sharing rather than electrostatic transfer.", "Blending covalent sharing vocabulary with metal-nonmetal electron transfer.", "Large ΔEN (>1.7) transfers electrons into ions attracted electrostatically.", 0.71),
    ("CHEM_ACID", "M_ACID_PH", "Higher pH Means Stronger Acid", "Scale Inversion", "Treating pH as directly proportional to [H+] instead of negative logarithmic.", "Forgetting the minus sign in pH = -log10([H+]).", "Every 1-unit drop in pH multiplies acidity [H+] by 10x.", 0.80),
    ("CHEM_ACID", "M_ACID_WEAK", "Confusing Concentration with Strength", "Boundary Confusion", "Calling a dilute strong acid 'weak' or concentrated weak acid 'strong'.", "Conflating molarity (amount dissolved) with percent ionization (Ka).", "Strength = degree of dissociation; concentration = moles per liter.", 0.74),

    ("BIO_GEN", "M_GEN_DOM", "Dominant Means More Common", "Conceptual Inversion", "Assuming dominant alleles are automatically more frequent in populations.", "Equating biochemical masking in heterozygotes with evolutionary prevalence.", "Dominance only describes heterozygote expression; allele frequency depends on evolution.", 0.73),
    ("BIO_GEN", "M_GEN_RATIO", "Applying 3:1 Ratio to Every Cross", "Overgeneralization", "Using the monohybrid Aa x Aa ratio for Aa x aa or dihybrid crosses.", "Memorizing 3:1 without drawing the actual parent gametes.", "Always extract unique parent gametes first, then populate the Punnett square.", 0.77),
    ("BIO_CELL", "M_CELL_O2", "Plants Do Not Perform Respiration", "Boundary Confusion", "Believing plants only photosynthesize and never run cellular respiration.", "Viewing photosynthesis and respiration as mutually exclusive kingdoms.", "Plants make glucose in chloroplasts and break it down in mitochondria continuously.", 0.79),
    ("BIO_CELL", "M_CELL_ATP", "Glycolysis Requires Oxygen", "Pathway Error", "Assuming all ATP-producing steps stop immediately without oxygen.", "Ignoring that glycolysis runs in the cytosol anaerobically.", "Glycolysis yields 2 net ATP without O2; the ETC requires O2 as final electron acceptor.", 0.74),
    ("BIO_ENZ", "M_ENZ_DG", "Enzymes Alter Reaction ΔG", "Thermodynamic Error", "Claiming catalysts shift overall free-energy change or equilibrium constant.", "Confusing activation energy barrier (Ea) with net reactant-product energy gap (ΔG).", "Enzymes lower Ea to speed rates, leaving ΔG and equilibrium position untouched.", 0.82),
    ("BIO_ENZ", "M_ENZ_COMP", "Competitive vs Noncompetitive Inhibition", "Mechanism Confusion", "Assuming raising substrate overcomes noncompetitive inhibition.", "Treating all inhibitors as competing directly for the active site.", "High [S] outcompetes active-site inhibitors only; allosteric inhibitors still drop Vmax.", 0.76),
    ("BIO_DNA", "M_DNA_DIR", "Polymerase Synthesizes 3'→5'", "Directionality Error", "Mixing up template reading direction with new strand elongation direction.", "Forgetting DNA polymerase can only add nucleotides to a free 3'-OH end.", "Template is read 3'→5'; new strand is ALWAYS built 5'→3'.", 0.80),
    ("BIO_DNA", "M_DNA_BASE", "RNA Uses Thymine Instead of Uracil", "Transcription Error", "Writing T instead of U when transcribing DNA into mRNA.", "Using DNA-to-DNA replication pairing rules during transcription.", "In mRNA: A pairs with U, T pairs with A, C pairs with G, G pairs with C.", 0.72),
]

# Helper to build question tuples cleanly:
# (concept_code, difficulty, text, options_dict, correct_key, explanation, distractor_map)
def _q(c, d, text, A, B, C, D, correct, exp, dmap):
    return (c, d, text, {"A": A, "B": B, "C": C, "D": D}, correct, exp, dmap)


QUESTIONS = [
    # ---------- MATH_QUAD (6) ----------
    _q("MATH_QUAD", "easy", "For x² - 6x + 9 = 0, how many distinct real roots exist?",
       "Two distinct real roots", "Exactly one repeated real root", "No real roots", "Infinitely many roots",
       "B", "The discriminant D = (-6)² - 4(1)(9) = 0, so the parabola touches the x-axis at one repeated root x = 3.",
       {"A": "M_QUAD_DISC", "C": "M_QUAD_DISC", "D": "M_QUAD_DISC"}),
    _q("MATH_QUAD", "easy", "In x² - 5x + 6 = 0, what is the value of -b in the quadratic formula?",
       "-5", "5", "6", "-6",
       "B", "Here a = 1, b = -5, c = 6. Therefore -b = -(-5) = +5.",
       {"A": "M_QUAD_SIGN", "C": "M_QUAD_SIGN", "D": "M_QUAD_SIGN"}),
    _q("MATH_QUAD", "medium", "Solve 2x² - 4x - 6 = 0 using the quadratic formula.",
       "x = -3 or x = 1", "x = 3 or x = -1", "x = 3 only", "No real roots",
       "B", "Dividing by 2 gives x² - 2x - 3 = 0 → (x - 3)(x + 1) = 0, so x = 3 or x = -1.",
       {"A": "M_QUAD_SIGN", "C": "M_QUAD_SIGN", "D": "M_QUAD_DISC"}),
    _q("MATH_QUAD", "medium", "A quadratic has discriminant D = -12. What does this tell you about its graph y = ax² + bx + c?",
       "Crosses the x-axis twice", "Tangent to the x-axis once", "Does not intersect the x-axis at all", "Opens downward only",
       "C", "A negative discriminant means no real solutions exist, so the parabola never crosses the x-axis.",
       {"A": "M_QUAD_DISC", "B": "M_QUAD_DISC", "D": "M_QUAD_SIGN"}),
    _q("MATH_QUAD", "hard", "For which value of k does x² + kx + 16 = 0 have exactly one repeated real root?",
       "k = 4 only", "k = ±8", "k = -16", "No value of k",
       "B", "For one repeated root, D = k² - 4(1)(16) = 0 → k² = 64 → k = +8 or k = -8.",
       {"A": "M_QUAD_SIGN", "C": "M_QUAD_DISC", "D": "M_QUAD_DISC"}),
    _q("MATH_QUAD", "hard", "The sum of roots of 3x² - 9x + 2 = 0 is:",
       "-3", "3", "2/3", "-2/3",
       "B", "By Vieta's formulas, sum of roots = -b/a = -(-9)/3 = 3.",
       {"A": "M_QUAD_SIGN", "C": "M_QUAD_DISC", "D": "M_QUAD_SIGN"}),

    # ---------- MATH_DERIV (6) ----------
    _q("MATH_DERIV", "easy", "What is the derivative of f(x) = sin(3x)?",
       "cos(3x)", "3cos(3x)", "-3cos(3x)", "sin(3)",
       "B", "Apply the chain rule: outer derivative cos(3x) times inner derivative d/dx(3x) = 3 → 3cos(3x).",
       {"A": "M_DERIV_CHAIN", "C": "M_DERIV_CHAIN", "D": "M_DERIV_PROD"}),
    _q("MATH_DERIV", "easy", "Using the product rule, what is d/dx [x · eˣ]?",
       "eˣ", "x · eˣ + eˣ", "x · eˣ", "2x · eˣ",
       "B", "(f·g)' = f'g + fg' = 1·eˣ + x·eˣ = (x + 1)eˣ.",
       {"A": "M_DERIV_PROD", "C": "M_DERIV_PROD", "D": "M_DERIV_PROD"}),
    _q("MATH_DERIV", "medium", "Find f'(x) for f(x) = (2x + 1)⁴.",
       "4(2x + 1)³", "8(2x + 1)³", "4(2)³", "2(2x + 1)³",
       "B", "Chain rule: 4(2x + 1)³ · d/dx(2x + 1) = 4(2x + 1)³ · 2 = 8(2x + 1)³.",
       {"A": "M_DERIV_CHAIN", "C": "M_DERIV_PROD", "D": "M_DERIV_CHAIN"}),
    _q("MATH_DERIV", "medium", "Differentiate g(x) = x² · sin(x).",
       "2x · cos(x)", "2x · sin(x) + x² · cos(x)", "x² · cos(x)", "2x · sin(x) - x² · cos(x)",
       "B", "By the product rule: (x²)'sin(x) + x²(sin x)' = 2x·sin(x) + x²·cos(x).",
       {"A": "M_DERIV_PROD", "C": "M_DERIV_PROD", "D": "M_DERIV_CHAIN"}),
    _q("MATH_DERIV", "hard", "What is d/dx [ln(x² + 5)]?",
       "1 / (x² + 5)", "2x / (x² + 5)", "2 / (x² + 5)", "2x · ln(x² + 5)",
       "B", "Chain rule on ln(u) gives u'/u = 2x / (x² + 5).",
       {"A": "M_DERIV_CHAIN", "C": "M_DERIV_CHAIN", "D": "M_DERIV_PROD"}),
    _q("MATH_DERIV", "hard", "If h(x) = x · cos(2x), compute h'(x).",
       "-2sin(2x)", "cos(2x) - 2x·sin(2x)", "cos(2x) - x·sin(2x)", "cos(2x) + 2x·sin(2x)",
       "B", "Product rule + chain rule: 1·cos(2x) + x·(-2sin(2x)) = cos(2x) - 2x·sin(2x).",
       {"A": "M_DERIV_PROD", "C": "M_DERIV_CHAIN", "D": "M_DERIV_CHAIN"}),

    # ---------- MATH_PROB (6) ----------
    _q("MATH_PROB", "easy", "Two events A and B are mutually exclusive with P(A)=0.3 and P(B)=0.4. What is P(A ∩ B)?",
       "0.12", "0", "0.7", "0.35",
       "B", "Mutually exclusive (disjoint) events cannot occur simultaneously, so P(A ∩ B) = 0.",
       {"A": "M_PROB_INDEP", "C": "M_PROB_INDEP", "D": "M_PROB_BASE"}),
    _q("MATH_PROB", "easy", "If A and B are independent with P(A)=0.5 and P(B)=0.4, what is P(A ∩ B)?",
       "0.9", "0.2", "0", "0.5",
       "B", "Independence implies P(A ∩ B) = P(A)·P(B) = 0.5 × 0.4 = 0.2.",
       {"A": "M_PROB_INDEP", "C": "M_PROB_INDEP", "D": "M_PROB_BASE"}),
    _q("MATH_PROB", "medium", "A rare disease affects 1% of people. A test has 90% sensitivity and 10% false-positive rate. If someone tests positive, their probability of having the disease is closest to:",
       "90%", "8%", "50%", "99%",
       "B", "Out of 1000 people: 10 sick (9 test +), 990 healthy (99 test +). P(sick|+) = 9/(9+99) ≈ 8.3%.",
       {"A": "M_PROB_BASE", "C": "M_PROB_BASE", "D": "M_PROB_BASE"}),
    _q("MATH_PROB", "medium", "Can two non-empty mutually exclusive events ever be independent?",
       "Yes, always", "No, because knowing one occurred forces the other's probability to 0", "Only when P(A)=P(B)", "Only when P(A)+P(B)=1",
       "B", "For disjoint events with P(A)>0 and P(B)>0, P(A∩B)=0 ≠ P(A)P(B), so they are dependent.",
       {"A": "M_PROB_INDEP", "C": "M_PROB_INDEP", "D": "M_PROB_BASE"}),
    _q("MATH_PROB", "hard", "Given P(A)=0.2, P(B|A)=0.75, P(B|A')=0.25, what is P(A|B)?",
       "0.75", "0.429", "0.15", "0.25",
       "B", "By Bayes: P(B)=0.2(0.75)+0.8(0.25)=0.35. P(A|B)=0.15/0.35 ≈ 0.429.",
       {"A": "M_PROB_BASE", "C": "M_PROB_INDEP", "D": "M_PROB_BASE"}),
    _q("MATH_PROB", "hard", "A card is drawn from a 52-card deck. Let A = 'Heart', B = 'Ace'. What is P(A|B)?",
       "1/52", "1/4", "13/52", "1/13",
       "B", "There are 4 Aces and 1 is a Heart, so P(Heart|Ace) = 1/4.",
       {"A": "M_PROB_BASE", "C": "M_PROB_BASE", "D": "M_PROB_INDEP"}),

    # ---------- MATH_LINALG (6) ----------
    _q("MATH_LINALG", "easy", "What is the determinant of [[3, 2], [1, 4]]?",
       "14", "10", "5", "12",
       "B", "det([[a,b],[c,d]]) = ad - bc = (3)(4) - (2)(1) = 12 - 2 = 10.",
       {"A": "M_LIN_DET", "C": "M_LIN_DET", "D": "M_LIN_DET"}),
    _q("MATH_LINALG", "easy", "For two square matrices A and B, which statement is true in general?",
       "AB is always equal to BA", "AB is generally NOT equal to BA", "det(A+B) = det(A)+det(B)", "Matrix multiplication is undefined",
       "B", "Matrix multiplication represents function composition and is non-commutative in general.",
       {"A": "M_LIN_COMM", "C": "M_LIN_DET", "D": "M_LIN_COMM"}),
    _q("MATH_LINALG", "medium", "If A is a 2×2 matrix with det(A) = 3, what is det(2A)?",
       "6", "12", "3", "9",
       "B", "Scaling a 2D transformation by k multiplies area by k²: det(2A) = 2²·det(A) = 4×3 = 12.",
       {"A": "M_LIN_DET", "C": "M_LIN_DET", "D": "M_LIN_COMM"}),
    _q("MATH_LINALG", "medium", "Which expression correctly expands (A + B)² for square matrices?",
       "A² + 2AB + B²", "A² + AB + BA + B²", "A² + B²", "2AB",
       "B", "Because AB ≠ BA in general, you must keep AB and BA separate: (A+B)(A+B) = A² + AB + BA + B².",
       {"A": "M_LIN_COMM", "C": "M_LIN_COMM", "D": "M_LIN_DET"}),
    _q("MATH_LINALG", "hard", "If det(A) = 0 for a square matrix A, which holds true?",
       "A is always invertible", "A maps space onto a lower dimension and has 0 as an eigenvalue", "A equals the zero matrix", "det(A + I) = 1 always",
       "B", "A zero determinant indicates linear dependence of columns, non-invertibility, and eigenvalue λ = 0.",
       {"A": "M_LIN_DET", "C": "M_LIN_DET", "D": "M_LIN_DET"}),
    _q("MATH_LINALG", "hard", "A 90° counter-clockwise rotation matrix R is multiplied by an x-axis reflection M. Comparing RM and MR:",
       "RM = MR always", "RM ≠ MR because orientation reversals and rotations do not commute", "det(RM) = 0", "MR is always identity",
       "B", "Applying reflection then rotation yields a different final axis orientation than rotation then reflection.",
       {"A": "M_LIN_COMM", "C": "M_LIN_DET", "D": "M_LIN_COMM"}),

    # ---------- PHYS_KINEM (6) ----------
    _q("PHYS_KINEM", "easy", "A ball is thrown straight upward. At its maximum height, its velocity and acceleration are:",
       "v = 0, a = 0", "v = 0, a = -9.8 m/s²", "v = max, a = 0", "v = -9.8 m/s, a = 0",
       "B", "Instantaneous velocity hits 0 at the peak, while gravity continuously accelerates it downward at -9.8 m/s².",
       {"A": "M_KIN_VELACC", "C": "M_KIN_VELACC", "D": "M_KIN_SLOPE"}),
    _q("PHYS_KINEM", "easy", "On a velocity-time (v-t) graph, what represents total displacement?",
       "Slope of the curve", "Area under the curve", "y-intercept", "Maximum height of the graph",
       "B", "Displacement is ∫v dt, which corresponds geometrically to the signed area under the v-t graph.",
       {"A": "M_KIN_SLOPE", "C": "M_KIN_SLOPE", "D": "M_KIN_VELACC"}),
    _q("PHYS_KINEM", "medium", "A car accelerates uniformly from 0 to 20 m/s in 4 seconds. How far does it travel?",
       "5 m", "40 m", "80 m", "20 m",
       "B", "Area of the v-t triangle = ½ × base × height = ½ × 4 s × 20 m/s = 40 m.",
       {"A": "M_KIN_SLOPE", "C": "M_KIN_SLOPE", "D": "M_KIN_VELACC"}),
    _q("PHYS_KINEM", "medium", "At the turnaround point of an object moving under constant deceleration, what happens to acceleration?",
       "It temporarily becomes zero", "It stays constant and non-zero", "It reverses sign instantly", "It doubles in magnitude",
       "B", "Velocity crosses zero while acceleration remains constant (e.g., negative) to change velocity from + to -.",
       {"A": "M_KIN_VELACC", "C": "M_KIN_VELACC", "D": "M_KIN_SLOPE"}),
    _q("PHYS_KINEM", "hard", "A horizontal line on a velocity-time graph at v = +8 m/s means the object is:",
       "Stationary", "Moving at constant velocity with zero acceleration", "Accelerating at 8 m/s²", "Returning to the origin",
       "B", "Slope of v-t is acceleration (0), while value v = +8 m/s shows constant forward motion.",
       {"A": "M_KIN_VELACC", "C": "M_KIN_SLOPE", "D": "M_KIN_SLOPE"}),
    _q("PHYS_KINEM", "hard", "A stone drops from rest (g = 10 m/s²). Ratio of distance fallen in the 1st second vs the 2nd second is:",
       "1 : 1", "1 : 3", "1 : 2", "1 : 4",
       "B", "In t=1 s: 5 m. In t=2 s: 20 m total, so 2nd second alone is 15 m. Ratio = 5:15 = 1:3.",
       {"A": "M_KIN_VELACC", "C": "M_KIN_SLOPE", "D": "M_KIN_SLOPE"}),

    # ---------- PHYS_NEWTON (6) ----------
    _q("PHYS_NEWTON", "easy", "A puck glides at constant velocity across frictionless ice. The net horizontal force on it is:",
       "Equal to its weight", "Zero", "Forward and constant", "Increasing with time",
       "B", "By Newton's 1st law, constant velocity means a = 0 and therefore F_net = 0.",
       {"A": "M_NEW_FORCE", "C": "M_NEW_FORCE", "D": "M_NEW_ACTION"}),
    _q("PHYS_NEWTON", "easy", "When a book rests on a table, the Newton's 3rd-law reaction pair to Earth's downward gravity on the book is:",
       "Normal force from the table upward on the book", "Upward gravitational pull of the book on Earth", "Friction from the table", "Zero",
       "B", "Action-reaction pairs involve the same two bodies and same force type: book pulls Earth upward gravitationally.",
       {"A": "M_NEW_ACTION", "C": "M_NEW_ACTION", "D": "M_NEW_FORCE"}),
    _q("PHYS_NEWTON", "medium", "Why do action and reaction forces never cancel each other out to produce equilibrium?",
       "One is always stronger", "They act on two different objects", "They are perpendicular", "Gravity blocks them",
       "B", "Only forces acting on the SAME object sum to determine its net acceleration.",
       {"A": "M_NEW_ACTION", "C": "M_NEW_ACTION", "D": "M_NEW_FORCE"}),
    _q("PHYS_NEWTON", "medium", "You push a heavy crate at constant speed across a rough floor with 120 N. The kinetic friction force is:",
       "0 N", "120 N opposite your push", "Less than 120 N", "Greater than 120 N",
       "B", "Constant speed implies F_net = 0, so friction balances your push at 120 N in the opposite direction.",
       {"A": "M_NEW_FORCE", "C": "M_NEW_FORCE", "D": "M_NEW_ACTION"}),
    _q("PHYS_NEWTON", "hard", "A small car collides head-on with a heavy truck. Comparing the impact force magnitude on each:",
       "Car experiences a much larger force", "Both experience the exact same force magnitude", "Truck experiences a larger force", "Force depends on speed only",
       "B", "By Newton's 3rd law, F_(truck on car) = -F_(car on truck). The car accelerates more only because its mass is smaller.",
       {"A": "M_NEW_ACTION", "C": "M_NEW_ACTION", "D": "M_NEW_FORCE"}),
    _q("PHYS_NEWTON", "hard", "A 4 kg block accelerates at 3 m/s² on a surface with 8 N friction. What applied force pulls it?",
       "12 N", "20 N", "4 N", "32 N",
       "B", "F_applied - f_k = ma → F_applied = 4(3) + 8 = 20 N.",
       {"A": "M_NEW_FORCE", "C": "M_NEW_FORCE", "D": "M_NEW_ACTION"}),

    # ---------- PHYS_CIRC (6) ----------
    _q("PHYS_CIRC", "easy", "Two 10 Ω resistors are connected in parallel. Their equivalent resistance is:",
       "20 Ω", "5 Ω", "10 Ω", "100 Ω",
       "B", "1/R_eq = 1/10 + 1/10 = 2/10 → R_eq = 5 Ω. Adding parallel branches reduces total resistance.",
       {"A": "M_CIRC_PARA", "C": "M_CIRC_PARA", "D": "M_CIRC_CURR"}),
    _q("PHYS_CIRC", "easy", "In a single series loop with a battery and two identical bulbs, the current leaving the battery compared to entering it is:",
       "Much larger because bulbs use up current", "Exactly the same", "Half as large", "Zero after the second bulb",
       "B", "Charge is conserved in steady-state circuits; current is identical everywhere in a series loop.",
       {"A": "M_CIRC_CURR", "C": "M_CIRC_CURR", "D": "M_CIRC_CURR"}),
    _q("PHYS_CIRC", "medium", "Adding a third resistor in parallel to an existing parallel network causes total circuit resistance to:",
       "Increase", "Decrease", "Remain unchanged", "Become infinite",
       "B", "Every added parallel branch creates another path for current, reducing equivalent resistance.",
       {"A": "M_CIRC_PARA", "C": "M_CIRC_PARA", "D": "M_CIRC_CURR"}),
    _q("PHYS_CIRC", "medium", "A 12 V battery powers a 4 Ω and 2 Ω resistor in series. What current flows through the 2 Ω resistor?",
       "6 A", "2 A", "3 A", "1 A",
       "B", "R_total = 4 + 2 = 6 Ω. I = V/R = 12/6 = 2 A through both series resistors.",
       {"A": "M_CIRC_CURR", "C": "M_CIRC_CURR", "D": "M_CIRC_PARA"}),
    _q("PHYS_CIRC", "hard", "A 6 Ω and 3 Ω resistor in parallel sit across a 12 V source. What total current leaves the battery?",
       "1.33 A", "6 A", "4 A", "2 A",
       "B", "R_eq = (6×3)/(6+3) = 2 Ω. Total I = 12/2 = 6 A (2 A + 4 A across the branches).",
       {"A": "M_CIRC_PARA", "C": "M_CIRC_CURR", "D": "M_CIRC_PARA"}),
    _q("PHYS_CIRC", "hard", "What quantity is 'used up' (converted to heat/light) as charge traverses a resistor?",
       "Current (charge flow)", "Electric potential energy per unit charge (voltage)", "Resistance", "Electrons themselves",
       "B", "Resistors dissipate electrical energy (causing voltage drop), while electrons and current flow continue.",
       {"A": "M_CIRC_CURR", "C": "M_CIRC_PARA", "D": "M_CIRC_CURR"}),

    # ---------- PHYS_WAVE (6) ----------
    _q("PHYS_WAVE", "easy", "When light passes from air into glass, which property stays constant?",
       "Speed", "Frequency", "Wavelength", "Direction",
       "B", "Frequency is determined solely by the source and never changes across media boundaries.",
       {"A": "M_WAVE_FREQ", "C": "M_WAVE_FREQ", "D": "M_WAVE_INTERF"}),
    _q("PHYS_WAVE", "easy", "After two pulses undergo complete destructive interference at the center of a rope, they:",
       "Stop and disappear", "Continue moving past each other unchanged", "Reflect backward", "Merge into half-energy pulses",
       "B", "Superposition is temporary; waves pass through one another with original shape and energy.",
       {"A": "M_WAVE_INTERF", "C": "M_WAVE_INTERF", "D": "M_WAVE_INTERF"}),
    _q("PHYS_WAVE", "medium", "A sound wave moves from air (340 m/s) into water (1480 m/s). Its wavelength:",
       "Decreases because speed increases", "Increases because frequency stays constant", "Stays identical", "Becomes zero",
       "B", "Since f = v/λ stays constant, higher speed v in water forces a proportionally longer wavelength λ.",
       {"A": "M_WAVE_FREQ", "C": "M_WAVE_FREQ", "D": "M_WAVE_INTERF"}),
    _q("PHYS_WAVE", "medium", "In a double-slit interference pattern, where does the energy 'missing' from dark fringes go?",
       "It is destroyed", "It appears in the bright constructive fringes", "It heats the air only", "It reflects back through the slits",
       "B", "Total energy is conserved and redistributed from destructive nodes to constructive antinodes.",
       {"A": "M_WAVE_INTERF", "C": "M_WAVE_INTERF", "D": "M_WAVE_FREQ"}),
    _q("PHYS_WAVE", "hard", "Green light (λ = 540 nm in air) enters a medium with refractive index n = 1.5. Its new wavelength is:",
       "810 nm", "360 nm", "540 nm", "270 nm",
       "B", "λ_medium = λ_air / n = 540 / 1.5 = 360 nm (frequency unchanged).",
       {"A": "M_WAVE_FREQ", "C": "M_WAVE_FREQ", "D": "M_WAVE_FREQ"}),
    _q("PHYS_WAVE", "hard", "Path difference between two coherent waves is 1.5 wavelengths. They produce:",
       "Constructive interference", "Complete destructive interference", "Double frequency", "Zero phase shift",
       "B", "Half-integer wavelength differences (1.5λ) align crest with trough, producing destructive interference.",
       {"A": "M_WAVE_INTERF", "C": "M_WAVE_FREQ", "D": "M_WAVE_INTERF"}),

    # ---------- CS_BIGO (6) ----------
    _q("CS_BIGO", "easy", "Two separate sequential for-loops each running n times have overall time complexity:",
       "O(n²)", "O(n)", "O(log n)", "O(2n)",
       "B", "Sequential loops add: n + n = 2n, and Big-O drops constant multipliers → O(n).",
       {"A": "M_BIGO_LOOP", "C": "M_BIGO_DROP", "D": "M_BIGO_DROP"}),
    _q("CS_BIGO", "easy", "A loop starts at i = n and executes `i = i // 2` until i == 0. Its time complexity is:",
       "O(n)", "O(log n)", "O(n/2)", "O(1)",
       "B", "Halving the search/loop space each step finishes in roughly log₂(n) iterations.",
       {"A": "M_BIGO_DROP", "C": "M_BIGO_DROP", "D": "M_BIGO_LOOP"}),
    _q("CS_BIGO", "medium", "An outer loop runs n times; inside, j starts at 1 and doubles (`j *= 2`) until j >= n. Complexity:",
       "O(n²)", "O(n log n)", "O(n + log n)", "O(log n)",
       "B", "The inner O(log n) loop runs per iteration of the outer O(n) loop, giving O(n log n).",
       {"A": "M_BIGO_LOOP", "C": "M_BIGO_LOOP", "D": "M_BIGO_DROP"}),
    _q("CS_BIGO", "medium", "Which Big-O expression is properly simplified for T(n) = 5n² + 100n + 2000?",
       "O(5n²)", "O(n²)", "O(n² + n)", "O(2000)",
       "B", "Asymptotic notation retains only the dominant term without leading constants → O(n²).",
       {"A": "M_BIGO_DROP", "C": "M_BIGO_DROP", "D": "M_BIGO_DROP"}),
    _q("CS_BIGO", "hard", "For `for i in range(n): for j in range(i, n): sum += 1`, what is the tight bound?",
       "O(n)", "O(n²)", "O(n log n)", "O(n²/2)",
       "B", "Total steps = n(n+1)/2 = ½n² + ½n, which simplifies asymptotically to Θ(n²).",
       {"A": "M_BIGO_LOOP", "C": "M_BIGO_LOOP", "D": "M_BIGO_DROP"}),
    _q("CS_BIGO", "hard", "Comparing algorithm A (1000n) vs algorithm B (0.01n²) for sufficiently large n:",
       "A is slower because 1000 > 0.01", "A is strictly faster as n → ∞", "They grow identically", "Depends on hardware only",
       "B", "Linear O(n) always beats quadratic O(n²) once n > 100,000, regardless of constants.",
       {"A": "M_BIGO_DROP", "C": "M_BIGO_DROP", "D": "M_BIGO_LOOP"}),

    # ---------- CS_RECUR (6) ----------
    _q("CS_RECUR", "easy", "What happens if a recursive function lacks a reachable base case?",
       "It automatically stops at 0", "It triggers infinite recursion and a stack overflow", "It turns into a for-loop", "It returns None immediately",
       "B", "Without a reachable terminating base case, call frames accumulate until the stack overflows.",
       {"A": "M_REC_BASE", "C": "M_REC_BASE", "D": "M_REC_STACK"}),
    _q("CS_RECUR", "easy", "What is the auxiliary space complexity of recursive factorial(n) (without tail-call optimization)?",
       "O(1)", "O(n)", "O(log n)", "O(n²)",
       "B", "n nested call frames remain on the call stack simultaneously → O(n) stack space.",
       {"A": "M_REC_STACK", "C": "M_REC_STACK", "D": "M_REC_STACK"}),
    _q("CS_RECUR", "medium", "Naive recursive Fibonacci `fib(n-1) + fib(n-2)` has time complexity approximately:",
       "O(n)", "O(2ⁿ)", "O(n²)", "O(log n)",
       "B", "Each call branches into two overlapping subproblems up to depth n, yielding exponential O(2ⁿ) calls.",
       {"A": "M_REC_STACK", "C": "M_REC_STACK", "D": "M_REC_BASE"}),
    _q("CS_RECUR", "medium", "Binary search implemented recursively on a sorted array of size n uses what stack space?",
       "O(1)", "O(log n)", "O(n)", "O(n log n)",
       "B", "Each recursive call halves the interval, so maximum call-stack depth is O(log n).",
       {"A": "M_REC_STACK", "C": "M_REC_STACK", "D": "M_REC_STACK"}),
    _q("CS_RECUR", "hard", "A recursive function `f(n)` checks `if n == 0: return 1; return f(n - 2)`. Calling `f(5)` causes:",
       "Returns 1", "Infinite recursion / stack overflow", "Returns 0", "Returns -1",
       "B", "f(5) → f(3) → f(1) → f(-1) → ... skips right past n == 0, making the base case unreachable.",
       {"A": "M_REC_BASE", "C": "M_REC_BASE", "D": "M_REC_BASE"}),
    _q("CS_RECUR", "hard", "Why does memoizing recursive Fibonacci cut time complexity from O(2ⁿ) to O(n)?",
       "It removes the base case", "Each unique subproblem fib(k) is computed once and cached", "It eliminates call stack space to O(1)", "It uses a hash sort",
       "B", "Caching transforms the exponential recursion tree into a linear DAG of n+1 unique states (still O(n) stack).",
       {"A": "M_REC_BASE", "C": "M_REC_STACK", "D": "M_REC_STACK"}),

    # ---------- CS_DS (6) ----------
    _q("CS_DS", "easy", "Which traversal guarantees the shortest path (fewest edges) in an unweighted graph?",
       "Depth-First Search (DFS)", "Breadth-First Search (BFS)", "Preorder traversal", "Random walk",
       "B", "BFS explores vertices in non-decreasing distance (hop count) from the source.",
       {"A": "M_DS_BFS", "C": "M_DS_BST", "D": "M_DS_BFS"}),
    _q("CS_DS", "easy", "In a valid Binary Search Tree (BST), an in-order traversal visits keys in:",
       "Random order", "Sorted ascending order", "Level order", "Reverse preorder",
       "B", "In-order traversal visits left subtree, root, then right subtree → strictly ascending order.",
       {"A": "M_DS_BST", "C": "M_DS_BFS", "D": "M_DS_BST"}),
    _q("CS_DS", "medium", "A tree has root 10, left child 5, and left child's right child 12. Is it a valid BST?",
       "Yes, because 12 > 5", "No, because 12 is in the left subtree of 10", "Yes, if right child of 10 is empty", "Cannot determine",
       "B", "Every node in the left subtree of 10 must be strictly < 10; checking only parent 5 misses the ancestor bound.",
       {"A": "M_DS_BST", "C": "M_DS_BST", "D": "M_DS_BST"}),
    _q("CS_DS", "medium", "Why might DFS return a suboptimal path between two nodes in an unweighted maze?",
       "DFS cannot reach goal nodes", "DFS dives deep along the first branch before checking shorter alternatives", "DFS uses a FIFO queue", "DFS requires negative weights",
       "B", "DFS may wander through a long corridor and reach the exit before exploring a 2-step neighbor path.",
       {"A": "M_DS_BFS", "C": "M_DS_BFS", "D": "M_DS_BFS"}),
    _q("CS_DS", "hard", "When validating a BST recursively, what parameters must each call carry?",
       "Only the current node", "Node plus inherited (min_bound, max_bound) range", "Node and its immediate parent only", "Node depth",
       "B", "Ancestor constraints require carrying valid open interval bounds (min, max) down the tree.",
       {"A": "M_DS_BST", "C": "M_DS_BST", "D": "M_DS_BST"}),
    _q("CS_DS", "hard", "On a graph with non-negative weighted edges, which replaces BFS for shortest paths?",
       "Standard DFS", "Dijkstra's algorithm (min-heap priority queue)", "In-order traversal", "Stack-based backtracking",
       "B", "When edge weights vary, Dijkstra orders expansion by cumulative distance rather than hop count.",
       {"A": "M_DS_BFS", "C": "M_DS_BST", "D": "M_DS_BFS"}),

    # ---------- CS_SQL (6) ----------
    _q("CS_SQL", "easy", "Which SQL clause filters groups created by GROUP BY based on COUNT(*) > 5?",
       "WHERE COUNT(*) > 5", "HAVING COUNT(*) > 5", "FILTER COUNT(*) > 5", "ORDER BY COUNT(*) > 5",
       "B", "WHERE filters individual rows BEFORE grouping; HAVING filters aggregated groups AFTER GROUP BY.",
       {"A": "M_SQL_WHERE", "C": "M_SQL_WHERE", "D": "M_SQL_WHERE"}),
    _q("CS_SQL", "easy", "A LEFT JOIN between Students (left) and Submissions (right) returns:",
       "Only students who submitted", "All students, with NULLs for those with no submission", "Only unmatched submissions", "Cartesian product always",
       "B", "LEFT JOIN preserves every row from the left table and fills unmatched right attributes with NULL.",
       {"A": "M_SQL_JOIN", "C": "M_SQL_JOIN", "D": "M_SQL_JOIN"}),
    _q("CS_SQL", "medium", "Why does `SELECT dept, AVG(salary) FROM emp WHERE AVG(salary) > 50000 GROUP BY dept` fail?",
       "AVG cannot be used in SELECT", "Aggregate functions cannot appear in WHERE because WHERE runs before GROUP BY", "Missing ORDER BY", "Wrong table alias",
       "B", "Logical SQL execution order runs WHERE before GROUP BY; aggregates must move to HAVING.",
       {"A": "M_SQL_WHERE", "C": "M_SQL_WHERE", "D": "M_SQL_JOIN"}),
    _q("CS_SQL", "medium", "Putting a filter `s.score > 80` on the right table inside the WHERE clause of a LEFT JOIN does what?",
       "Keeps all left rows with NULLs", "Effectively converts the LEFT JOIN into an INNER JOIN", "Deletes the left table", "Duplicates every row",
       "B", "Rows where s.score is NULL fail `s.score > 80` in WHERE, dropping unmatched left rows.",
       {"A": "M_SQL_JOIN", "C": "M_SQL_JOIN", "D": "M_SQL_JOIN"}),
    _q("CS_SQL", "hard", "To list departments having more than 10 active employees, you should:",
       "Put `status='active' AND COUNT(*)>10` in WHERE", "Filter `status='active'` in WHERE, GROUP BY dept, and put `COUNT(*)>10` in HAVING", "Put both in HAVING without GROUP BY", "Use LEFT JOIN only",
       "B", "Row predicates belong in WHERE; group-level aggregate predicates belong in HAVING.",
       {"A": "M_SQL_WHERE", "C": "M_SQL_WHERE", "D": "M_SQL_JOIN"}),
    _q("CS_SQL", "hard", "How can you find users in `users` who have zero rows in `orders`?",
       "INNER JOIN and check NULL", "LEFT JOIN orders ON ... WHERE orders.id IS NULL", "CROSS JOIN orders", "GROUP BY orders.id",
       "B", "LEFT JOIN retains all users; filtering `orders.id IS NULL` selects precisely those with no matching order.",
       {"A": "M_SQL_JOIN", "C": "M_SQL_JOIN", "D": "M_SQL_WHERE"}),

    # ---------- CHEM_STOICH (6) ----------
    _q("CHEM_STOICH", "easy", "To balance `H₂ + O₂ → H₂O`, you should:",
       "Change H₂O to H₂O₂", "Place coefficients: 2H₂ + O₂ → 2H₂O", "Remove one O atom from O₂", "Change H₂ to H₄",
       "B", "Never alter chemical subscripts (that changes the substance); adjust only leading coefficients.",
       {"A": "M_STO_COEFF", "C": "M_STO_COEFF", "D": "M_STO_COEFF"}),
    _q("CHEM_STOICH", "easy", "In `2H₂ + O₂ → 2H₂O`, if you have 10 g of H₂ (2 g/mol) and 10 g of O₂ (32 g/mol), the limiting reagent is:",
       "H₂ because it is lighter per molecule", "O₂ because 0.31 mol O₂ < 2.5 mol H₂ pairs", "Neither — equal masses react equally", "H₂O",
       "B", "Moles: 10/2 = 5 mol H₂; 10/32 = 0.3125 mol O₂ (needs only 0.625 mol H₂). O₂ runs out first.",
       {"A": "M_STO_MASS", "C": "M_STO_MASS", "D": "M_STO_COEFF"}),
    _q("CHEM_STOICH", "medium", "Why can't you simply pick the reactant with fewer grams as the limiting reagent?",
       "Grams are irrelevant in chemistry", "Different molar masses and stoichiometric ratios mean equal grams contain different mole counts", "Products limit reactants", "Heat changes mass",
       "B", "Reactions occur in integer mole ratios, so mass must be converted to moles and divided by coefficient.",
       {"A": "M_STO_MASS", "C": "M_STO_COEFF", "D": "M_STO_MASS"}),
    _q("CHEM_STOICH", "medium", "Changing `NO` to `NO₂` while balancing an equation violates what rule?",
       "Ideal gas law", "Chemical identity is defined by subscripts, not coefficients", "Le Chatelier's principle", "Avogadro's hypothesis",
       "B", "NO (nitric oxide) and NO₂ (nitrogen dioxide) are entirely different compounds.",
       {"A": "M_STO_COEFF", "C": "M_STO_MASS", "D": "M_STO_COEFF"}),
    _q("CHEM_STOICH", "hard", "For `N₂ + 3H₂ → 2NH₃`, reacting 2 mol N₂ with 4 mol H₂ produces how many moles of NH₃?",
       "4 mol", "2.67 mol", "6 mol", "2 mol",
       "B", "Divide by coeff: N₂ → 2/1=2; H₂ → 4/3=1.33 (limiting). NH₃ = 4 × (2/3) = 2.67 mol.",
       {"A": "M_STO_MASS", "C": "M_STO_COEFF", "D": "M_STO_MASS"}),
    _q("CHEM_STOICH", "hard", "When 4.0 mol of Al reacts with 3.0 mol of O₂ (`4Al + 3O₂ → 2Al₂O₃`), moles of Al₂O₃ formed:",
       "4.0 mol", "2.0 mol", "3.0 mol", "7.0 mol",
       "B", "Exact stoichiometric match (4/4 = 1 and 3/3 = 1) yields 2.0 mol of Al₂O₃.",
       {"A": "M_STO_COEFF", "C": "M_STO_MASS", "D": "M_STO_MASS"}),

    # ---------- CHEM_EQUIL (6) ----------
    _q("CHEM_EQUIL", "easy", "At dynamic chemical equilibrium, what MUST be equal?",
       "Concentrations of reactants and products", "Forward and reverse reaction rates", "Molar masses on both sides", "Volumes of gas and liquid",
       "B", "Equilibrium guarantees equal forward and reverse rates; concentrations remain constant, not necessarily equal.",
       {"A": "M_EQ_RATE", "C": "M_EQ_SOLID", "D": "M_EQ_RATE"}),
    _q("CHEM_EQUIL", "easy", "For `CaCO₃(s) ⇌ CaO(s) + CO₂(g)`, the equilibrium expression K_c equals:",
       "[CaO][CO₂]/[CaCO₃]", "[CO₂]", "1/[CO₂]", "[CaO]/[CaCO₃]",
       "B", "Pure solids (s) have constant unit activity and are omitted from K expressions → K_c = [CO₂].",
       {"A": "M_EQ_SOLID", "C": "M_EQ_RATE", "D": "M_EQ_SOLID"}),
    _q("CHEM_EQUIL", "medium", "If an equilibrium constant K = 1 × 10⁶, at equilibrium the mixture contains:",
       "Equal reactants and products", "Predominantly products", "Predominantly reactants", "Zero reactants and zero products",
       "B", "Large K indicates [products] >> [reactants] at equilibrium, while rates are still equal.",
       {"A": "M_EQ_RATE", "C": "M_EQ_RATE", "D": "M_EQ_SOLID"}),
    _q("CHEM_EQUIL", "medium", "Adding more solid CaCO₃(s) to `CaCO₃(s) ⇌ CaO(s) + CO₂(g)` at equilibrium will:",
       "Shift equilibrium strongly right", "Produce no shift in [CO₂] equilibrium", "Shift equilibrium left", "Double K_c",
       "B", "Because pure solids have constant activity and do not enter Q or K, adding more solid does not shift equilibrium.",
       {"A": "M_EQ_SOLID", "C": "M_EQ_SOLID", "D": "M_EQ_RATE"}),
    _q("CHEM_EQUIL", "hard", "When reaction quotient Q > K at a given temperature, the system:",
       "Is already at equilibrium", "Shifts toward reactants until Q = K", "Shifts toward products", "Changes the value of K",
       "B", "Excess product ratio means the reverse reaction dominates until Q decreases to equal K.",
       {"A": "M_EQ_RATE", "C": "M_EQ_RATE", "D": "M_EQ_SOLID"}),
    _q("CHEM_EQUIL", "hard", "Which species is correctly INCLUDED in K_c expressions?",
       "Pure solid NaCl(s)", "Aqueous ions Ag⁺(aq) and gaseous CO₂(g)", "Pure liquid H₂O(l) solvent", "All coefficients without powers",
       "B", "Only gases and aqueous solutes with variable concentration/partial pressure enter K_c.",
       {"A": "M_EQ_SOLID", "C": "M_EQ_SOLID", "D": "M_EQ_RATE"}),

    # ---------- CHEM_BOND (6) ----------
    _q("CHEM_BOND", "easy", "CO₂ has two polar C=O bonds yet the overall molecule is nonpolar because:",
       "Carbon cancels oxygen electronegativity", "Linear geometry cancels the equal opposing bond dipoles", "CO₂ is ionic", "Oxygen shares zero electrons",
       "B", "The two C=O bond dipoles point 180° apart in linear CO₂, summing to a net dipole of zero.",
       {"A": "M_BOND_POL", "C": "M_BOND_ION", "D": "M_BOND_ION"}),
    _q("CHEM_BOND", "easy", "In NaCl, the bond forms primarily through:",
       "Equal sharing of valence electrons", "Electron transfer creating electrostatically attracted Na⁺ and Cl⁻ ions", "Hydrogen bonding", "Metallic sea of electrons",
       "B", "Large electronegativity difference transfers an electron from Na to Cl, forming an ionic bond.",
       {"A": "M_BOND_ION", "C": "M_BOND_POL", "D": "M_BOND_ION"}),
    _q("CHEM_BOND", "medium", "Compare CCl₄ (tetrahedral) and CHCl₃ (tetrahedral, asymmetric):",
       "Both are polar because they have C–Cl bonds", "CCl₄ is nonpolar; CHCl₃ is polar due to broken symmetry", "Both are nonpolar", "CCl₄ is ionic",
       "B", "Symmetric CCl₄ cancels all four C–Cl dipoles; replacing one Cl with H leaves a net dipole in CHCl₃.",
       {"A": "M_BOND_POL", "C": "M_BOND_POL", "D": "M_BOND_ION"}),
    _q("CHEM_BOND", "medium", "Why is H₂O bent (~104.5°) and strongly polar?",
       "It is ionic", "Two lone pairs on oxygen bend the molecule so O–H dipoles reinforce", "Hydrogen is more electronegative than oxygen", "It has double bonds",
       "B", "Bent geometry prevents the two polar O–H dipoles from canceling, yielding a large net dipole.",
       {"A": "M_BOND_ION", "C": "M_BOND_POL", "D": "M_BOND_POL"}),
    _q("CHEM_BOND", "hard", "BF₃ (trigonal planar, 3 B–F bonds) is overall:",
       "Strongly polar because F is most electronegative", "Nonpolar because three equal dipoles at 120° cancel", "Ionic", "Bent polar",
       "B", "Vector sum of three identical dipoles separated by 120° in a plane equals zero.",
       {"A": "M_BOND_POL", "C": "M_BOND_ION", "D": "M_BOND_POL"}),
    _q("CHEM_BOND", "hard", "As electronegativity difference ΔEN rises from 0 to 2.5, bonding character progresses:",
       "Ionic → Polar covalent → Nonpolar", "Nonpolar covalent → Polar covalent → Ionic", "Always covalent", "Metallic → Covalent",
       "B", "Larger ΔEN creates increasingly unequal sharing until electrons transfer into ions.",
       {"A": "M_BOND_ION", "C": "M_BOND_ION", "D": "M_BOND_POL"}),

    # ---------- CHEM_ACID (6) ----------
    _q("CHEM_ACID", "easy", "Solution X has pH 2 and solution Y has pH 4. How does [H⁺] compare?",
       "Y is twice as acidic as X", "X has 100× higher [H⁺] than Y", "X is half as acidic as Y", "They are equal",
       "B", "Each pH unit represents a factor of 10 in [H⁺]; ΔpH = 2 means 10² = 100× more acidic.",
       {"A": "M_ACID_PH", "C": "M_ACID_PH", "D": "M_ACID_WEAK"}),
    _q("CHEM_ACID", "easy", "A 0.001 M solution of HCl (a strong acid) is considered:",
       "A weak acid because it is dilute", "A dilute strong acid", "A concentrated weak base", "Neutral (pH 7)",
       "B", "Strength measures percent dissociation (HCl ≈ 100%); concentration measures molarity (0.001 M).",
       {"A": "M_ACID_WEAK", "C": "M_ACID_WEAK", "D": "M_ACID_PH"}),
    _q("CHEM_ACID", "medium", "If [H⁺] in a solution is 1 × 10⁻⁵ M, what is its pH?",
       "-5", "5", "9", "10⁻⁵",
       "B", "pH = -log₁₀(10⁻⁵) = -(-5) = 5.",
       {"A": "M_ACID_PH", "C": "M_ACID_PH", "D": "M_ACID_WEAK"}),
    _q("CHEM_ACID", "medium", "Comparing 2.0 M acetic acid (weak) and 0.01 M HCl (strong):",
       "Acetic acid is stronger because 2.0 M > 0.01 M", "HCl is the stronger acid (full ionization), even though acetic acid is more concentrated", "Both ionize identically", "HCl has pH > 7",
       "B", "Acid strength depends on Ka / degree of ionization, not molar concentration.",
       {"A": "M_ACID_WEAK", "C": "M_ACID_WEAK", "D": "M_ACID_PH"}),
    _q("CHEM_ACID", "hard", "When pH increases from 3.0 to 6.0, hydrogen ion concentration [H⁺] has:",
       "Increased 3×", "Decreased by a factor of 1,000", "Doubled", "Decreased by 3×",
       "B", "ΔpH = +3 shifts [H⁺] by 10⁻³ = 1/1000 of its original value.",
       {"A": "M_ACID_PH", "C": "M_ACID_PH", "D": "M_ACID_PH"}),
    _q("CHEM_ACID", "hard", "Which best explains why a buffer resists drastic pH swings upon adding small amounts of acid?",
       "Buffers have pH = 7 always", "A weak acid and its conjugate base neutralize added OH⁻ or H⁺", "Buffers contain pure strong acid", "Buffers stop logarithmic math",
       "B", "Conjugate base absorbs incoming H⁺; weak acid neutralizes incoming OH⁻.",
       {"A": "M_ACID_PH", "C": "M_ACID_WEAK", "D": "M_ACID_PH"}),

    # ---------- BIO_GEN (6) ----------
    _q("BIO_GEN", "easy", "A dominant genetic trait is guaranteed to be:",
       "The most common trait in the population", "Expressed phenotypically in a heterozygote (Aa)", "Always beneficial for survival", "Inherited only from fathers",
       "B", "Dominance refers solely to expression in heterozygotes, not allele frequency in populations.",
       {"A": "M_GEN_DOM", "C": "M_GEN_DOM", "D": "M_GEN_RATIO"}),
    _q("BIO_GEN", "easy", "What expected phenotypic ratio results from a test cross `Aa × aa` (complete dominance)?",
       "3 dominant : 1 recessive", "1 dominant : 1 recessive", "100% dominant", "9 : 3 : 3 : 1",
       "B", "Gametes: Aa gives {A, a}; aa gives {a}. Offspring are 50% Aa (dominant) and 50% aa (recessive).",
       {"A": "M_GEN_RATIO", "C": "M_GEN_DOM", "D": "M_GEN_RATIO"}),
    _q("BIO_GEN", "medium", "Polydactyly (extra fingers) is dominant yet rare worldwide because:",
       "Dominant alleles always disappear", "Dominance does not control population allele frequency", "It switches to recessive in adults", "Punnett ratios forbid it",
       "B", "A trait can be dominant in heterozygotes while its allele frequency remains extremely low.",
       {"A": "M_GEN_DOM", "C": "M_GEN_DOM", "D": "M_GEN_RATIO"}),
    _q("BIO_GEN", "medium", "In a cross `Aa × Aa`, what fraction of offspring are expected to be homozygous recessive (aa)?",
       "1/2", "1/4", "3/4", "0",
       "B", "Grid gives AA, Aa, Aa, aa → 1 out of 4 (25%) is aa.",
       {"A": "M_GEN_RATIO", "C": "M_GEN_RATIO", "D": "M_GEN_DOM"}),
    _q("BIO_GEN", "hard", "Two heterozygotes for two unlinked traits (`AaBb × AaBb`) produce classic phenotypic ratio:",
       "3 : 1", "9 : 3 : 3 : 1", "1 : 1 : 1 : 1", "2 : 1 : 1",
       "B", "Independent assortment combines two 3:1 ratios: (3+1)(3+1) = 9:3:3:1.",
       {"A": "M_GEN_RATIO", "C": "M_GEN_RATIO", "D": "M_GEN_DOM"}),
    _q("BIO_GEN", "hard", "Two parents with dominant phenotype have a recessive child (aa). The parents' genotypes MUST be:",
       "Both AA", "Both heterozygous (Aa)", "One AA, one aa", "Both aa",
       "B", "Each parent must pass an `a` allele while still expressing the dominant phenotype → Aa × Aa.",
       {"A": "M_GEN_DOM", "C": "M_GEN_RATIO", "D": "M_GEN_RATIO"}),

    # ---------- BIO_CELL (6) ----------
    _q("BIO_CELL", "easy", "Do green plants perform cellular respiration?",
       "No, they only perform photosynthesis", "Yes, continuously in mitochondria to generate ATP", "Only when seedlings lack leaves", "Only when oxygen is absent",
       "B", "Plants create glucose via photosynthesis and oxidize it via cellular respiration day and night.",
       {"A": "M_CELL_O2", "C": "M_CELL_O2", "D": "M_CELL_ATP"}),
    _q("BIO_CELL", "easy", "Which stage of cellular respiration occurs in the cytosol and does NOT require oxygen?",
       "Electron Transport Chain", "Glycolysis", "Oxidative phosphorylation", "Krebs cycle",
       "B", "Glycolysis splits glucose into pyruvate anaerobically, netting 2 ATP and 2 NADH.",
       {"A": "M_CELL_ATP", "C": "M_CELL_ATP", "D": "M_CELL_ATP"}),
    _q("BIO_CELL", "medium", "What is the critical role of O₂ in aerobic cellular respiration?",
       "Splits glucose directly in glycolysis", "Acts as the final electron acceptor at the end of the ETC", "Produces chloroplasts", "Carries CO₂ out of mitochondria",
       "B", "O₂ accepts electrons and H⁺ at Complex IV forming H₂O, sustaining the proton gradient.",
       {"A": "M_CELL_ATP", "C": "M_CELL_O2", "D": "M_CELL_ATP"}),
    _q("BIO_CELL", "medium", "At midnight in complete darkness, a healthy potted plant:",
       "Produces O₂ and absorbs CO₂", "Continues cellular respiration, consuming O₂ and releasing CO₂", "Performs zero metabolic activity", "Breaks down chlorophyll for ATP",
       "B", "Light-dependent photosynthesis stops, while mitochondrial respiration runs continuously.",
       {"A": "M_CELL_O2", "C": "M_CELL_O2", "D": "M_CELL_ATP"}),
    _q("BIO_CELL", "hard", "If oxygen suddenly disappears, why does the Krebs cycle halt even though O₂ isn't a direct reactant?",
       "Glucose freezes", "NADH/FADH₂ accumulate because the ETC stalls, depleting NAD⁺/FAD", "Glycolysis stops instantly", "Pyruvate turns into oxygen",
       "B", "Without O₂ to regenerate oxidized electron carriers at the ETC, the Krebs cycle runs out of NAD⁺ and FAD.",
       {"A": "M_CELL_O2", "C": "M_CELL_ATP", "D": "M_CELL_O2"}),
    _q("BIO_CELL", "hard", "Fermentation allows cells under anaerobic conditions to continue glycolysis mainly by:",
       "Producing 30 extra ATP", "Regenerating NAD⁺ from NADH", "Creating O₂ internally", "Running the ETC backward",
       "B", "Reducing pyruvate regenerates NAD⁺ needed to keep glycolysis running for 2 net ATP.",
       {"A": "M_CELL_ATP", "C": "M_CELL_O2", "D": "M_CELL_ATP"}),

    # ---------- BIO_ENZ (6) ----------
    _q("BIO_ENZ", "easy", "How does an enzyme speed up a biochemical reaction?",
       "By making ΔG more negative", "By lowering the activation energy (Ea) barrier", "By shifting equilibrium constant K", "By heating the cell",
       "B", "Enzymes stabilize the transition state to lower Ea without altering overall ΔG or equilibrium.",
       {"A": "M_ENZ_DG", "C": "M_ENZ_DG", "D": "M_ENZ_COMP"}),
    _q("BIO_ENZ", "easy", "A competitive inhibitor binds to:",
       "An allosteric site only", "The enzyme's active site, competing with substrate", "Product molecules", "ATP exclusively",
       "B", "Competitive inhibitors mimic substrate geometry and reversibly occupy the active site.",
       {"A": "M_ENZ_COMP", "C": "M_ENZ_DG", "D": "M_ENZ_COMP"}),
    _q("BIO_ENZ", "medium", "If you add a large excess of substrate to an enzyme with a noncompetitive inhibitor, V_max:",
       "Fully recovers to normal", "Remains lower than the uninhibited V_max", "Increases above normal", "Reverses ΔG",
       "B", "Noncompetitive inhibitors bind elsewhere and cannot be displaced by substrate, permanently lowering effective V_max.",
       {"A": "M_ENZ_COMP", "C": "M_ENZ_COMP", "D": "M_ENZ_DG"}),
    _q("BIO_ENZ", "medium", "Adding a catalyst to a reversible reaction `A ⇌ B` changes:",
       "Equilibrium ratio [B]/[A]", "Time required to reach equilibrium", "Overall enthalpy ΔH", "Net free-energy change ΔG",
       "B", "Both forward and reverse Ea fall equally, so equilibrium is reached faster at the same composition.",
       {"A": "M_ENZ_DG", "C": "M_ENZ_DG", "D": "M_ENZ_DG"}),
    _q("BIO_ENZ", "hard", "On a Michaelis-Menten curve, a competitive inhibitor produces:",
       "Lower V_max and unchanged K_m", "Unchanged V_max and higher apparent K_m", "Higher V_max and lower K_m", "Zero slope everywhere",
       "B", "High [S] overcomes competition so V_max stays intact, while more substrate is needed to hit ½V_max (higher apparent K_m).",
       {"A": "M_ENZ_COMP", "C": "M_ENZ_COMP", "D": "M_ENZ_DG"}),
    _q("BIO_ENZ", "hard", "Which parameter is STRICTLY invariant before and after adding an enzyme?",
       "Reaction rate", "Thermodynamic ΔG between reactants and products", "Transition-state energy", "Activation energy Ea",
       "B", "Enzymes provide a kinetic shortcut only; initial and final state energies remain unchanged.",
       {"A": "M_ENZ_DG", "C": "M_ENZ_DG", "D": "M_ENZ_DG"}),

    # ---------- BIO_DNA (6) ----------
    _q("BIO_DNA", "easy", "DNA polymerase synthesizes a new DNA strand in which direction?",
       "3' → 5'", "5' → 3'", "Both directions equally", "Randomly from center",
       "B", "DNA polymerase adds nucleotides exclusively to the free 3'-OH group, building the new strand 5'→3'.",
       {"A": "M_DNA_DIR", "C": "M_DNA_DIR", "D": "M_DNA_BASE"}),
    _q("BIO_DNA", "easy", "Transcribe the DNA template strand `3'-TACGGT-5'` into mRNA:",
       "5'-ATGGCA-3'", "5'-AUGCCA-3'", "3'-AUGCCA-5'", "5'-UACGGT-3'",
       "B", "Complement rules for mRNA (A→U, T→A, C→G, G→C) built antiparallel: 3'-TACGGT-5' → 5'-AUGCCA-3'.",
       {"A": "M_DNA_BASE", "C": "M_DNA_DIR", "D": "M_DNA_BASE"}),
    _q("BIO_DNA", "medium", "If the DNA template strand is read by RNA polymerase in the 3'→5' direction, the mRNA grows:",
       "3' → 5'", "5' → 3'", "From middle outward", "Antiparallel to itself",
       "B", "Antiparallel base pairing forces mRNA elongation 5'→3' as the template is read 3'→5'.",
       {"A": "M_DNA_DIR", "C": "M_DNA_DIR", "D": "M_DNA_BASE"}),
    _q("BIO_DNA", "medium", "Why are Okazaki fragments produced on the lagging strand during DNA replication?",
       "RNA replaces DNA on lagging strand", "Polymerase can only synthesize 5'→3', away from the opening fork", "Helicase runs backward", "Thymine blocks synthesis",
       "B", "Because the lagging strand runs 5'→3' into the fork, polymerase builds short discontinuous 5'→3' segments.",
       {"A": "M_DNA_BASE", "C": "M_DNA_DIR", "D": "M_DNA_BASE"}),
    _q("BIO_DNA", "hard", "Which nucleotide base is present in mRNA but absent from nuclear DNA?",
       "Cytosine", "Uracil", "Guanine", "Adenine",
       "B", "RNA replaces DNA's thymine (T) with uracil (U), pairing with adenine (A).",
       {"A": "M_DNA_BASE", "C": "M_DNA_BASE", "D": "M_DNA_BASE"}),
    _q("BIO_DNA", "hard", "Given DNA coding (non-template) strand `5'-ATGCTAG-3'`, the matching mRNA transcript is:",
       "5'-UACGAUC-3'", "5'-AUGCUAG-3'", "5'-ATGCTAG-3'", "3'-AUGCUAG-5'",
       "B", "The coding strand matches mRNA in sequence and 5'→3' orientation, except T is replaced by U.",
       {"A": "M_DNA_BASE", "C": "M_DNA_BASE", "D": "M_DNA_DIR"}),
]

# 12 fictional students with varied ability profiles
STUDENTS = [
    ("Aarav Sharma", "aarav.demo@trinivex.ai", "Demo@2026", "AS", "B.Tech Year 2", "Crack Adaptive STEM Diagnostics", 0.56, 7, 1480),
    ("Meera Nair", "meera.nair@trinivex.ai", "Student@2026", "MN", "B.Tech Year 2", "Master Calculus & Algorithms", 0.78, 12, 2340),
    ("Rohan Verma", "rohan.verma@trinivex.ai", "Student@2026", "RV", "B.Tech Year 1", "Strengthen Physics Foundations", 0.42, 4, 920),
    ("Ananya Rao", "ananya.rao@trinivex.ai", "Student@2026", "AR", "B.Tech Year 3", "Excel in ML & Linear Algebra", 0.84, 15, 2810),
    ("Kabir Patel", "kabir.patel@trinivex.ai", "Student@2026", "KP", "B.Tech Year 1", "Overcome Chemistry Misconceptions", 0.36, 3, 740),
    ("Diya Reddy", "diya.reddy@trinivex.ai", "Student@2026", "DR", "B.Tech Year 2", "Prepare for Technical Placements", 0.68, 9, 1890),
    ("Vikram Iyer", "vikram.iyer@trinivex.ai", "Student@2026", "VI", "B.Tech Year 2", "Master Recursion & Graph Theory", 0.61, 6, 1540),
    ("Sneha Joshi", "sneha.joshi@trinivex.ai", "Student@2026", "SJ", "B.Tech Year 1", "Build Consistent Study Streak", 0.49, 5, 1180),
    ("Aditya Menon", "aditya.menon@trinivex.ai", "Student@2026", "AM", "B.Tech Year 3", "Deepen Systems & Database Mastery", 0.73, 10, 2120),
    ("Ishita Gupta", "ishita.gupta@trinivex.ai", "Student@2026", "IG", "B.Tech Year 1", "Balance Physics & Biology Prep", 0.39, 2, 810),
    ("Nikhil Das", "nikhil.das@trinivex.ai", "Student@2026", "ND", "B.Tech Year 2", "Close Probability Knowledge Gaps", 0.58, 6, 1390),
    ("Priya Kulkarni", "priya.k@trinivex.ai", "Student@2026", "PK", "B.Tech Year 3", "Maintain Top Mastery Across Subjects", 0.86, 14, 2960),
]

TEACHERS = [
    ("Dr. Kavya Rao", "dr.kavya@trinivex.ai", "Teacher@2026", "KR", "Lead Educator · STEM"),
    ("Prof. Arjun Sen", "arjun.sen@trinivex.ai", "Teacher@2026", "AS", "Faculty · CS & Math"),
]


def seed_database(force: bool = False) -> None:
    init_db()
    conn = get_db()
    cur = conn.cursor()

    existing_users = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if existing_users > 0 and not force:
        conn.close()
        return

    if force:
        tables = [
            "achievements", "detected_misconceptions", "mastery_history",
            "student_mastery", "responses", "assessments", "questions",
            "misconceptions", "concepts", "subjects", "sessions_auth", "users",
        ]
        for t in tables:
            cur.execute(f"DELETE FROM {t}")

    rng = random.Random(42)
    stark = StarkEngine()
    loki = LokiEngine()

    # 1. Subjects
    subject_ids: Dict[str, int] = {}
    for code, name, desc, color, icon in SUBJECTS:
        cur.execute(
            "INSERT INTO subjects (code, name, description, accent_color, icon_name) VALUES (?, ?, ?, ?, ?)",
            (code, name, desc, color, icon),
        )
        subject_ids[code] = cur.lastrowid

    # 2. Concepts
    concept_ids: Dict[str, int] = {}
    concept_meta: Dict[int, Dict] = {}
    for scode, ccode, name, desc, l0, t, g, s, prereq in CONCEPTS:
        sid = subject_ids[scode]
        cur.execute(
            """INSERT INTO concepts
               (subject_id, code, name, description, bkt_p_l0, bkt_p_t, bkt_p_g, bkt_p_s, prerequisite_code)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (sid, ccode, name, desc, l0, t, g, s, prereq),
        )
        cid = cur.lastrowid
        concept_ids[ccode] = cid
        concept_meta[cid] = {
            "id": cid, "code": ccode, "name": name, "subject_id": sid,
            "subject_code": scode, "bkt_p_l0": l0, "bkt_p_t": t, "bkt_p_g": g, "bkt_p_s": s,
        }

    # 3. Misconceptions
    misc_lookup: Dict[str, Dict] = {}
    for ccode, mcode, title, cat, desc, why, tip, sev in MISCONCEPTIONS:
        cid = concept_ids[ccode]
        cur.execute(
            """INSERT INTO misconceptions
               (code, concept_id, title, category, description, why_it_happens, corrective_tip, severity_base)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (mcode, cid, title, cat, desc, why, tip, sev),
        )
        misc_lookup[mcode] = {
            "id": cur.lastrowid, "code": mcode, "concept_id": cid, "title": title,
            "category": cat, "description": desc, "why_it_happens": why,
            "corrective_tip": tip, "severity_base": sev,
        }

    # 4. Questions (120 diagnostic MCQs)
    diff_map = {"easy": 1.0, "medium": 2.0, "hard": 3.0}
    questions_by_concept: Dict[int, List[Dict]] = {cid: [] for cid in concept_meta}
    all_questions: List[Dict] = []

    for ccode, diff, text, opts, correct, exp, dmap in QUESTIONS:
        cid = concept_ids[ccode]
        sid = concept_meta[cid]["subject_id"]
        dval = diff_map[diff]
        cur.execute(
            """INSERT INTO questions
               (concept_id, subject_id, difficulty, difficulty_value, question_text,
                options_json, correct_option, explanation, distractor_misconceptions_json, tags)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (cid, sid, diff, dval, text, json.dumps(opts), correct, exp, json.dumps(dmap), f"{ccode},{diff}"),
        )
        qobj = {
            "id": cur.lastrowid,
            "concept_id": cid,
            "subject_id": sid,
            "difficulty": diff,
            "difficulty_value": dval,
            "options": opts,
            "correct_option": correct,
            "distractor_map": dmap,
        }
        questions_by_concept[cid].append(qobj)
        all_questions.append(qobj)

    # 5. Teachers
    for name, email, pw, initials, dept in TEACHERS:
        cur.execute(
            """INSERT INTO users (name, email, password_hash, role, avatar_initials, grade_level, learning_goal, onboarded)
               VALUES (?, ?, ?, 'teacher', ?, ?, 'Monitor cohort mastery & interventions', 1)""",
            (name, email, generate_password_hash(pw), initials, dept),
        )

    # 6. Students + Realistic BKT-processed historical logs
    now = datetime.utcnow()
    for s_idx, (name, email, pw, initials, grade, goal, base_skill, streak, xp) in enumerate(STUDENTS):
        cur.execute(
            """INSERT INTO users
               (name, email, password_hash, role, avatar_initials, grade_level, learning_goal,
                preferred_difficulty, onboarded, streak_days, xp_points)
               VALUES (?, ?, ?, 'student', ?, ?, ?, 'adaptive', 1, ?, ?)""",
            (name, email, generate_password_hash(pw), initials, grade, goal, streak, xp),
        )
        uid = cur.lastrowid

        # Give each student a realistic mix of strong & weak subjects
        subject_offsets = {
            sid: rng.uniform(-0.22, 0.22) for sid in subject_ids.values()
        }
        # Ensure Aarav Demo has memorable weak spots for live hackathon demo!
        if email == "aarav.demo@trinivex.ai":
            subject_offsets[subject_ids["MATH"]] = -0.10
            subject_offsets[subject_ids["PHYS"]] = -0.16
            subject_offsets[subject_ids["CS"]] = +0.20
            subject_offsets[subject_ids["CHEM"]] = -0.05
            subject_offsets[subject_ids["BIO"]] = +0.14

        mastery_state: Dict[int, Tuple[float, int, int]] = {}  # cid -> (p, attempts, correct)
        misc_counts: Dict[str, int] = {}

        # Initialize student mastery table with prior BKT values
        for cid, cm in concept_meta.items():
            p0 = float(cm["bkt_p_l0"])
            unc0 = stark.compute_uncertainty(p0, 0)
            mastery_state[cid] = (p0, 0, 0)
            cur.execute(
                """INSERT INTO student_mastery (user_id, concept_id, mastery_prob, uncertainty, attempts_count, correct_count)
                   VALUES (?, ?, ?, ?, 0, 0)""",
                (uid, cid, p0, unc0),
            )
            cur.execute(
                """INSERT INTO mastery_history (user_id, concept_id, mastery_prob, uncertainty, event_type, recorded_at)
                   VALUES (?, ?, ?, ?, 'initial', ?)""",
                (uid, cid, p0, unc0, (now - timedelta(days=21)).isoformat(sep=" ", timespec="seconds")),
            )

        # Simulate 3 completed historical diagnostic sessions over past 18 days
        num_sessions = 4 if email == "aarav.demo@trinivex.ai" else 3
        for sess_i in range(num_sessions):
            sess_time = now - timedelta(days=(num_sessions - sess_i) * 4 + rng.randint(0, 1))
            sess_questions = rng.sample(all_questions, k=10 if sess_i < 2 else 8)

            cur.execute(
                """INSERT INTO assessments (user_id, subject_id, mode, status, target_questions,
                   correct_count, answered_count, avg_information_gain, started_at, completed_at)
                   VALUES (?, NULL, 'adaptive', 'completed', ?, 0, 0, 0.0, ?, ?)""",
                (
                    uid,
                    len(sess_questions),
                    sess_time.isoformat(sep=" ", timespec="seconds"),
                    (sess_time + timedelta(minutes=12)).isoformat(sep=" ", timespec="seconds"),
                ),
            )
            aid = cur.lastrowid
            sess_correct = 0
            eig_sum = 0.0

            for q_idx, q in enumerate(sess_questions):
                cid = q["concept_id"]
                cm = concept_meta[cid]
                m_before, attempts, correct_so_far = mastery_state[cid]

                # True latent probability influenced by student archetype + subject offset + difficulty
                skill = max(0.12, min(0.95, base_skill + subject_offsets[cm["subject_id"]] - (q["difficulty_value"] - 2.0) * 0.14 + sess_i * 0.04))
                is_correct = 1 if rng.random() < skill else 0

                if is_correct:
                    selected = q["correct_option"]
                else:
                    wrongs = [k for k in q["options"].keys() if k != q["correct_option"]]
                    # Favor distractors mapped to the first recurring misconception for realism
                    selected = wrongs[0] if rng.random() < 0.62 else rng.choice(wrongs)

                bkt = BKTParams(cm["bkt_p_l0"], cm["bkt_p_t"], cm["bkt_p_g"], cm["bkt_p_s"])
                sres = stark.update_mastery(
                    concept_id=cid,
                    concept_name=cm["name"],
                    mastery_before=m_before,
                    attempts_count=attempts,
                    is_correct=bool(is_correct),
                    difficulty_value=q["difficulty_value"],
                    bkt_params=bkt,
                )
                lres = loki.analyze_response(
                    is_correct=bool(is_correct),
                    selected_option=selected,
                    correct_option=q["correct_option"],
                    distractor_map=q["distractor_map"],
                    misconception_lookup=misc_lookup,
                    prior_occurrences_by_code=misc_counts,
                    concept_questions=questions_by_concept[cid],
                    current_question_id=q["id"],
                )

                # Approximate EIG logged during historical session
                eig_val = max(0.02, round(abs(sres.uncertainty_before - sres.uncertainty_after) * 1.4, 4))
                eig_sum += eig_val
                sess_correct += is_correct
                mastery_state[cid] = (sres.mastery_after, attempts + 1, correct_so_far + is_correct)
                rtime = (sess_time + timedelta(seconds=q_idx * 55)).isoformat(sep=" ", timespec="seconds")

                cur.execute(
                    """INSERT INTO responses
                       (assessment_id, user_id, question_id, concept_id, selected_option, is_correct,
                        response_time_sec, mastery_before, mastery_after, predicted_p_correct,
                        uncertainty_before, uncertainty_after, information_gain, misconception_id,
                        engine_trace_json, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        aid, uid, q["id"], cid, selected, is_correct,
                        round(rng.uniform(10.0, 42.0), 1),
                        sres.mastery_before, sres.mastery_after, sres.predicted_p_correct_bkt,
                        sres.uncertainty_before, sres.uncertainty_after, eig_val,
                        lres.misconception_id,
                        json.dumps({"stark": sres.to_dict(), "loki": lres.to_dict()}),
                        rtime,
                    ),
                )

                cur.execute(
                    """INSERT INTO mastery_history (user_id, concept_id, mastery_prob, uncertainty, event_type, recorded_at)
                       VALUES (?, ?, ?, ?, 'response', ?)""",
                    (uid, cid, sres.mastery_after, sres.uncertainty_after, rtime),
                )

                if lres.misconception_detected and lres.misconception_id and lres.misconception_code:
                    mcode = lres.misconception_code
                    misc_counts[mcode] = misc_counts.get(mcode, 0) + 1
                    existing_dm = cur.execute(
                        "SELECT id, occurrences FROM detected_misconceptions WHERE user_id = ? AND misconception_id = ?",
                        (uid, lres.misconception_id),
                    ).fetchone()
                    if existing_dm:
                        cur.execute(
                            "UPDATE detected_misconceptions SET occurrences = occurrences + 1, last_detected_at = ?, question_id = ?, resolved = 0 WHERE id = ?",
                            (rtime, q["id"], existing_dm["id"]),
                        )
                    else:
                        cur.execute(
                            """INSERT INTO detected_misconceptions
                               (user_id, misconception_id, question_id, assessment_id, occurrences, resolved, last_detected_at)
                               VALUES (?, ?, ?, ?, 1, 0, ?)""",
                            (uid, lres.misconception_id, q["id"], aid, rtime),
                        )

            cur.execute(
                "UPDATE assessments SET correct_count = ?, answered_count = ?, avg_information_gain = ? WHERE id = ?",
                (sess_correct, len(sess_questions), round(eig_sum / max(1, len(sess_questions)), 4), aid),
            )

        # Ensure Aarav Demo has 2 crisp recurring misconceptions right away for LOKI showcase
        if email == "aarav.demo@trinivex.ai":
            demo_miscs = [
                ("M_DERIV_CHAIN", 3),
                ("M_CIRC_PARA", 2),
                ("M_QUAD_SIGN", 2),
            ]
            for mcode, occ in demo_miscs:
                m = misc_lookup[mcode]
                sample_q = questions_by_concept[m["concept_id"]][0]["id"]
                existing_dm = cur.execute(
                    "SELECT id FROM detected_misconceptions WHERE user_id = ? AND misconception_id = ?",
                    (uid, m["id"]),
                ).fetchone()
                if existing_dm:
                    cur.execute(
                        "UPDATE detected_misconceptions SET occurrences = MAX(occurrences, ?), resolved = 0 WHERE id = ?",
                        (occ, existing_dm["id"]),
                    )
                else:
                    cur.execute(
                        """INSERT INTO detected_misconceptions
                           (user_id, misconception_id, question_id, assessment_id, occurrences, resolved, last_detected_at)
                           VALUES (?, ?, ?, NULL, ?, 0, ?)""",
                        (uid, m["id"], sample_q, occ, now.isoformat(sep=" ", timespec="seconds")),
                    )

        # Persist final mastery snapshots
        for cid, (p_val, att, cor) in mastery_state.items():
            unc = stark.compute_uncertainty(p_val, att) if att > 0 else 1.0
            has_active_misc = cur.execute(
                """SELECT dm.misconception_id FROM detected_misconceptions dm
                   JOIN misconceptions m ON m.id = dm.misconception_id
                   WHERE dm.user_id = ? AND m.concept_id = ? AND dm.resolved = 0
                   ORDER BY dm.occurrences DESC LIMIT 1""",
                (uid, cid),
            ).fetchone()
            rem_active = bool(att > 0 and p_val < 0.80 and has_active_misc is not None)
            rem_misc_id = int(has_active_misc[0]) if (rem_active and has_active_misc) else None
            state_key = stark.learning_state_key(p_val, att, rem_active)
            diff_val = "easy" if (att == 0 or rem_active or p_val < 0.50) else ("hard" if p_val >= 0.80 else "medium")
            cur.execute(
                """UPDATE student_mastery
                   SET mastery_prob = ?, uncertainty = ?, attempts_count = ?, correct_count = ?,
                       is_assessed = ?, learning_state = ?, current_difficulty = ?,
                       remediation_active = ?, remediation_progress = 0,
                       remediation_misconception_id = ?, last_updated = ?
                   WHERE user_id = ? AND concept_id = ?""",
                (
                    round(p_val, 4), unc, att, cor,
                    1 if att > 0 else 0, state_key, diff_val,
                    1 if rem_active else 0, rem_misc_id,
                    now.isoformat(sep=" ", timespec="seconds"), uid, cid,
                ),
            )

        # Achievements
        badges = [
            ("FIRST_DIAG", "First Diagnostic", "Completed your inaugural adaptive diagnostic.", "blue"),
        ]
        if streak >= 5:
            badges.append(("STREAK_5", "5-Day Neural Streak", "Sustained focused diagnostic practice for 5+ days.", "gold"))
        if base_skill >= 0.70:
            badges.append(("SCHOLAR_CORE", "Core Mastery Scholar", "Reached high mastery across multiple STEM domains.", "blue"))
        if len(misc_counts) >= 2:
            badges.append(("ERROR_HUNTER", "Pattern Uncovered", "LOKI mapped your first recurring misconception signature.", "violet"))
        for bcode, btitle, bdesc, bacc in badges:
            cur.execute(
                "INSERT OR IGNORE INTO achievements (user_id, badge_code, title, description, accent) VALUES (?, ?, ?, ?, ?)",
                (uid, bcode, btitle, bdesc, bacc),
            )

    # All users inserted in a fresh seed are synthetic examples.
    cur.execute("UPDATE users SET is_demo=1 WHERE email LIKE '%@trinivex.ai'")
    cur.execute("""INSERT OR IGNORE INTO teacher_roster(teacher_id,student_id)
        SELECT t.id,s.id FROM users t CROSS JOIN users s
        WHERE t.role='teacher' AND t.is_demo=1 AND s.role='student' AND s.is_demo=1""")
    conn.commit()
    conn.close()


if __name__ == "__main__":
    seed_database(force=False)
    print("Seeded TRINIVEX database successfully.")
