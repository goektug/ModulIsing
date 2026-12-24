# Figures

The three figures in this folder are by **Raymond Chang, Codebat Technologies Inc.**, and are included with his
permission. He made them from the data in this folder at commit 2c8e9ede802e, before F4 and the F3 control were run.

| File | What it shows | Data behind it |
| --- | --- | --- |
| `Figure_1_Field_Activity.png` | How many target cells a negative field changes, on the same starting lattice, against the starting density, for f = −2/3, −1/3 and −1/6 and each size (16², 32², 4³, 5³). The shaded band is the starting-density range of the F3 control. | Medians from `../field_active.txt`: 10 lattices per size and density, exact live count k = round(s·n). |
| `Figure_2_Narrow_Window_Coverage.png` | In the narrow window (f = −2/3 at starting density 3/8, f = −1/3 at 1/2), how many field records have at least one zero-field record at the same starting count with a target density within 0.02. At 32² none do; the smallest gaps are 6.05 and 7.62 percentage points. | `../field_map.csv`, 20 records per field and condition. Descriptive coverage, not a match rate after sampling. |
| `Figure_3_Reciprocal_Same_Target_Design.png` | The four tasks of F4: from one starting lattice, a target under each rule, each inverted under both rules (A and D native, B and C cross). Reachability is reported from B and C; inversion cost is compared only where both rules have a verified predecessor. | Design only; no solver results. |

Figure 1 was drawn from the rounded medians, before the individual measurements were kept. All 960 measurements are
now in `../field_active.csv`, and Raymond Chang has offered a version of Figure 1 that shows them and their spread.

The F4 and F3 results themselves are in `../README.md`, `../field_recip_report.txt` and `../field_f3_report.txt`.
