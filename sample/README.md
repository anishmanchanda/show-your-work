# The Catch

Two college offers. One looks cheaper because of a scholarship, and the scholarship depends on your grades. The Catch shows how small a slip makes it the expensive one.

**Try it:** [[DEMO]]

Example from the page: Mississippi State is $12,200 cheaper than Arkansas over four years, until 3 of 10 first-year courses come in one letter lower. Then it costs $46,800 more.

In India, BML Munjal with its top scholarship is ₹4,80,000 cheaper than Bennett over four years, at first-year fees. But BML Munjal's needs an 8.5 average and Bennett's needs 8. From a 9.0 average, 6 of 10 courses coming in one letter lower makes BML Munjal ₹8,70,000 dearer.

## What it does
1. You type in two offers, or load one of nine real colleges, seven in the US and two in India. Any currency works, with US letter grades or the 10-point scale used in India.
2. You type the grades you expect.
3. It finds the fewest courses that, each one letter lower, make the cheaper offer cost more. The same grades count at both colleges, so a slip can cost you both scholarships.
4. Press any grade to try it yourself. Prices and yearly checks update straight away.

It handles a minimum average, a minimum number of credits a year, a first check after year one or two, and a warning year.

## Why
A US government report estimated that 91% of colleges leave out or understate what students will really pay in their aid offers ([GAO-23-104708](https://www.gao.gov/products/gao-23-104708)). The tools we found compare prices. We found none that links your grades to which offer is cheaper.

## How it works
`src/engine.js` goes through college one year at a time. For each year it works out every total the grades could add up to if some courses came in a letter lower, and keeps the fewest courses needed to reach each one. After each yearly check it records which scholarships survive. At the end it picks the smallest slip where the cheaper offer costs more. Grade sums are whole numbers, so sitting exactly on the minimum counts as keeping it.

## What we tested
- 1,000 random cases match a separate check that tries every combination. 634 of them have grade rules at both colleges.
- The seven US colleges make 21 pairs. In 11, losing the cheaper college's scholarship at its first check makes it the dearer one. When the same grades count at both, starting from our example grades (3.27 average), 7 of 21 flip.
- Results are in `docs/test-output.txt` and `docs/colleges-result.txt`.

## Limits
- We planned to check 16 US colleges and stopped at 7 that published every figure we needed. They aren't a fair sample.
- Prices stay the same each year, and a lost scholarship stays lost. Fees really do rise at both Indian colleges. We checked their published yearly fees, and the answer stays the same.
- Letters on the 10-point scale differ between colleges. We used O, A+, A, B+, B, C, P and F.
- It doesn't check rules such as service hours, or colleges that check every term.
- No students have tested it yet. It isn't financial advice.

## Run it
You need Python 3 to serve the page, and Node 20 or later for the tests. There's nothing to install.
```
./run.sh     # then open http://localhost:8000
./test.sh
```
Our plan, with the goals we set before testing and the ones we missed, is in `docs/PLAN.md`.
