"""Curated transfer questions. Additive, safe to run on existing databases."""
import json
from database import get_db

# code, tier, prompt, four choices, correct letter, rationale, distractor misconception codes.
ITEMS = [
("MATH_QUAD","easy","For x² + 4x + 4 = 0, which description of its roots is correct?",["One repeated root x = -2","One repeated root x = 2","Two distinct roots -2 and 2","No real roots"],"A","D = 16 - 16 = 0; x = -b/(2a) = -2.",["M_QUAD_SIGN","M_QUAD_DISC","M_QUAD_DISC"]),
("MATH_DERIV","easy","Differentiate x · sin(2x).",["2x cos(2x)","sin(2x) + x cos(2x)","sin(2x) + 2x cos(2x)","2 cos(2x)"],"C","Use the product rule: sin(2x) + x times the chain-rule derivative 2cos(2x).",["M_DERIV_PROD","M_DERIV_CHAIN","M_DERIV_PROD"]),
("MATH_DERIV","medium","Differentiate (3x - 1)³.",["3(3x - 1)²","9(3x - 1)²","(3x - 1)²","9(3x - 1)³"],"B","The outer derivative is 3(3x-1)² and the inner derivative is 3.",["M_DERIV_CHAIN","M_DERIV_CHAIN","M_DERIV_CHAIN"]),
("MATH_DERIV","hard","Find d/dx [x² exp(4x)].",["2x exp(4x)","4x² exp(4x)","(2x + x²)exp(4x)","(2x + 4x²)exp(4x)"],"D","Apply product and chain rules: 2x e^(4x) + 4x² e^(4x).",["M_DERIV_PROD","M_DERIV_PROD","M_DERIV_CHAIN"]),
("MATH_PROB","easy","A fair die is rolled. Given that the result is even, what is P(result = 6)?",["1/6","1/3","1/2","0"],"B","The conditioned sample space is {2,4,6}, with one favorable result.",["M_PROB_BASE","M_PROB_BASE","M_PROB_INDEP"]),
("MATH_LINALG","easy","A = [[1,2],[0,1]], B = [[2,0],[0,1]]. What is AB?",["[[2,4],[0,1]]","[[3,2],[0,2]]","[[2,2],[0,1]]","[[2,0],[0,1]]"],"C","Row-by-column multiplication gives [[2,2],[0,1]]. BA is different.",["M_LIN_COMM","M_LIN_DET","M_LIN_DET"]),
("PHYS_KINEM","easy","At the highest point of a vertically thrown ball (no air resistance), which is true?",["Velocity is zero and acceleration is downward g","Both velocity and acceleration are zero","Velocity is zero and acceleration is upward g","Acceleration is the area under its velocity-time graph"],"A","Gravity continues downward even when vertical velocity is momentarily zero.",["M_KIN_VELACC","M_KIN_VELACC","M_KIN_SLOPE"]),
("PHYS_NEWTON","easy","A book slides on a frictionless horizontal surface at constant velocity. What is the net horizontal force?",["A constant forward force","A backward force opposing movement","Weight and normal forces cancel as a Newton's third-law pair","Zero"],"D","Constant velocity implies zero acceleration, hence zero net force. Third-law pairs act on different objects.",["M_NEW_FORCE","M_NEW_FORCE","M_NEW_ACTION"]),
("PHYS_CIRC","easy","Two 6-ohm resistors are connected in parallel. What is their equivalent resistance?",["12 ohms","3 ohms","6 ohms because current is consumed","0 ohms"],"B","1/R = 1/6 + 1/6, giving R = 3 ohms. Charge is conserved.",["M_CIRC_PARA","M_CIRC_CURR","M_CIRC_PARA"]),
("PHYS_WAVE","easy","Light enters glass from air. Which quantity remains unchanged at the boundary?",["Speed","Wavelength","Frequency","All light energy disappears"],"C","Frequency stays fixed by the source; speed and wavelength change.",["M_WAVE_FREQ","M_WAVE_FREQ","M_WAVE_INTERF"]),
("CS_BIGO","easy","An algorithm runs an n-iteration loop inside another n-iteration loop, and then 5 extra operations. What is its Big-O?",["O(n²)","O(n)","O(5n²) as a distinct asymptotic class","O(1)"],"A","The nested loops perform n² iterations; constant additions or factors do not change Big-O.",["M_BIGO_LOOP","M_BIGO_DROP","M_BIGO_LOOP"]),
("CS_RECUR","easy","For f(n) = f(n-1) + 1, which change ensures termination for nonnegative integer n?",["Remove the condition for n=0","Call f(n+1) instead","Ignore recursive stack frames","Return 0 when n=0"],"D","The reachable base case f(0)=0 stops recursion. Each call otherwise consumes stack space.",["M_REC_BASE","M_REC_BASE","M_REC_STACK"]),
("CS_DS","easy","Which algorithm finds the shortest number of edges from a source in an unweighted graph?",["DFS","BFS","A local-only binary-search-tree check","A preorder tree traversal"],"B","BFS explores nodes layer by layer, so first visit gives the fewest edges.",["M_DS_BFS","M_DS_BST","M_DS_BFS"]),
("CS_SQL","easy","Which clause filters groups whose COUNT(*) exceeds 5?",["WHERE COUNT(*) > 5","INNER JOIN COUNT(*) > 5","HAVING COUNT(*) > 5","ORDER BY COUNT(*) > 5"],"C","HAVING is evaluated after grouping; WHERE filters input rows, not aggregate groups.",["M_SQL_WHERE","M_SQL_JOIN","M_SQL_WHERE"]),
("CHEM_STOICH","easy","For 2H₂ + O₂ → 2H₂O, 2 mol H₂ reacts with excess O₂. How much water forms?",["2 mol","1 mol","4 mol","Change H₂O to H₂O₂ to balance"],"A","The balanced 2:2 H₂-to-H₂O mole ratio gives 2 mol water. Subscripts identify substances.",["M_STO_MASS","M_STO_MASS","M_STO_COEFF"]),
("CHEM_EQUIL","easy","At dynamic equilibrium in a closed system, what must be equal?",["All reactant and product concentrations","Concentrations of pure solids in the equilibrium expression","Amounts of reactants and products","Forward and reverse reaction rates"],"D","Rates are equal; concentrations are constant but not necessarily equal.",["M_EQ_RATE","M_EQ_SOLID","M_EQ_RATE"]),
("CHEM_BOND","easy","Why is CO₂ nonpolar despite polar C=O bonds?",["Electrons transfer completely between C and O","Its linear shape cancels equal opposing bond dipoles","Every molecule with polar bonds is polar","The bonds themselves have no polarity"],"B","CO₂ is linear and symmetric so its two bond dipoles cancel.",["M_BOND_ION","M_BOND_POL","M_BOND_POL"]),
("CHEM_ACID","easy","Which aqueous solution has the higher hydrogen-ion concentration?",["pH 5","Both pH 2 and pH 5 are equal","pH 2","It depends only on the acid label, not pH"],"C","pH = -log10[H+]; pH 2 has 1000 times higher [H+] than pH 5.",["M_ACID_PH","M_ACID_PH","M_ACID_WEAK"]),
("BIO_GEN","easy","For Aa × aa with complete dominance, what fraction of offspring are expected to show the recessive phenotype?",["1/2","1/4","0 because the dominant allele is always more common","3/4"],"A","Gametes yield Aa and aa equally; aa shows the recessive trait.",["M_GEN_RATIO","M_GEN_DOM","M_GEN_RATIO"]),
("BIO_CELL","easy","Which process can occur without oxygen in plant and animal cells?",["Neither; plants do not respire","Electron transport in aerobic respiration only","Glycolysis requires oxygen","Glycolysis"],"D","Glycolysis occurs in the cytosol without directly requiring oxygen, in both plants and animals.",["M_CELL_O2","M_CELL_ATP","M_CELL_ATP"]),
("BIO_ENZ","easy","What does an enzyme change in a catalyzed reaction?",["Overall Gibbs free energy change","Activation energy","Equilibrium constant","Competitive inhibitors always destroy active sites"],"B","Enzymes lower activation energy without changing overall ΔG or equilibrium.",["M_ENZ_DG","M_ENZ_DG","M_ENZ_COMP"]),
("BIO_DNA","easy","During transcription, which direction is new RNA synthesized?",["3′ to 5′","RNA uses thymine in place of uracil","5′ to 3′","Either direction simultaneously"],"C","RNA polymerase adds nucleotides to the 3′ end, synthesizing 5′→3′. RNA uses uracil.",["M_DNA_DIR","M_DNA_BASE","M_DNA_DIR"]),
]

def ensure_transfer_questions():
    conn=get_db()
    try:
        for code,tier,prompt,choices,correct,explanation,wrong_codes in ITEMS:
            concept=conn.execute("SELECT id,subject_id FROM concepts WHERE code=?",(code,)).fetchone()
            if not concept:
                continue
            if conn.execute("SELECT 1 FROM questions WHERE concept_id=? AND question_text=?",(concept["id"],prompt)).fetchone():
                continue
            options=dict(zip("ABCD",choices))
            distractors=dict(zip([k for k in "ABCD" if k!=correct],wrong_codes))
            conn.execute("""INSERT INTO questions(concept_id,subject_id,difficulty,difficulty_value,
                question_text,options_json,correct_option,explanation,distractor_misconceptions_json,tags)
                VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (concept["id"],concept["subject_id"],tier,{"easy":1,"medium":2,"hard":3}[tier],
                 prompt,json.dumps(options,ensure_ascii=False),correct,explanation,json.dumps(distractors),"transfer,curated"))
        conn.commit()
    finally:
        conn.close()
