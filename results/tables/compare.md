| Instance | chi (ref) | Algorithm | Colours (valid runs) | Valid | Outcome | Mean time (s) | Work |
|---|---|---|---|---|---|---|---|
| myciel3 | 4 | Backtracking | 4 | 100% | PROVED optimal | 0.00 | 73 nodes |
| myciel3 | 4 | GA | 4.00 +- 0.00 (best 4, worst 4) | 100% | hit 10/10 | 0.29 | 501 gen / 50430 evals |
| myciel3 | 4 | MA | 4.00 +- 0.00 (best 4, worst 4) | 100% | hit 10/10 | 1.50 | 501 gen / 50430 evals + 498881 LS steps |
| myciel4 | 5 | Backtracking | 5 | 100% | PROVED optimal | 0.03 | 32849 nodes |
| myciel4 | 5 | GA | 5.00 +- 0.00 (best 5, worst 5) | 100% | hit 10/10 | 0.51 | 517 gen / 52480 evals |
| myciel4 | 5 | MA | 5.00 +- 0.00 (best 5, worst 5) | 100% | hit 10/10 | 1.85 | 506 gen / 51440 evals + 500625 LS steps |
| myciel5 | 6 | Backtracking | no colouring | 0% | timeout, chi >= 5 | 10.00 | 9846929 nodes |
| myciel5 | 6 | GA | 6.00 +- 0.00 (best 6, worst 6) | 100% | hit 10/10 | 1.26 | 582 gen / 59740 evals |
| myciel5 | 6 | MA | 6.00 +- 0.00 (best 6, worst 6) | 100% | hit 10/10 | 2.95 | 515 gen / 53140 evals + 502126 LS steps |
| queen5_5 | 5 | Backtracking | 5 | 100% | PROVED optimal | 0.00 | 37 nodes |
| queen5_5 | 5 | GA | 5.60 +- 0.80 (best 5, worst 7) | 100% | hit 6/10 | 0.91 | 571 gen / 58150 evals |
| queen5_5 | 5 | MA | 5.00 +- 0.00 (best 5, worst 5) | 100% | hit 10/10 | 2.23 | 512 gen / 52390 evals + 502212 LS steps |
| queen6_6 | 7 | Backtracking | 7 | 100% | PROVED optimal | 0.02 | 11609 nodes |
| queen6_6 | 7 | GA | 8.00 +- 0.00 (best 8, worst 8) | 100% | hit 0/10 | 1.44 | 600 gen / 61210 evals |
| queen6_6 | 7 | MA | 7.20 +- 0.40 (best 7, worst 8) | 100% | hit 8/10 | 3.39 | 557 gen / 57020 evals + 550918 LS steps |
| queen7_7 | 7 | Backtracking | 7 | 100% | PROVED optimal | 0.90 | 447097 nodes |
| queen7_7 | 7 | GA | 8.90 +- 0.30 (best 8, worst 9) | 100% | hit 0/10 | 2.61 | 716 gen / 73170 evals |
| queen7_7 | 7 | MA | 8.00 +- 0.63 (best 7, worst 9) | 100% | hit 2/10 | 4.79 | 521 gen / 53790 evals + 512328 LS steps |
| queen8_8 | 9 | Backtracking | no colouring | 0% | timeout, chi >= 8 | 10.00 | 2029325 nodes |
| queen8_8 | 9 | GA | 10.00 +- 0.00 (best 10, worst 10) | 100% | hit 0/10 | 10.01 | 637 gen / 65530 evals |
| queen8_8 | 9 | MA | 9.90 +- 0.30 (best 9, worst 10) | 100% | hit 1/10 | 10.01 | 318 gen / 33690 evals + 308667 LS steps |
| gnp_30_0.2 | 4* | Backtracking | 4 | 100% | PROVED optimal | 0.00 | 50 nodes |
| gnp_30_0.2 | 4* | GA | 4.00 +- 0.00 (best 4, worst 4) | 100% | hit 10/10 | 1.92 | 540 gen / 54790 evals |
| gnp_30_0.2 | 4* | MA | 4.00 +- 0.00 (best 4, worst 4) | 100% | hit 10/10 | 5.44 | 507 gen / 51480 evals + 503899 LS steps |
| gnp_50_0.3 | 6* | Backtracking | 6 | 100% | PROVED optimal | 0.06 | 12903 nodes |
| gnp_50_0.3 | 6* | GA | 7.10 +- 0.30 (best 7, worst 8) | 100% | hit 0/10 | 5.54 | 635 gen / 64990 evals |
| gnp_50_0.3 | 6* | MA | 6.10 +- 0.30 (best 6, worst 7) | 100% | hit 9/10 | 7.96 | 512 gen / 52890 evals + 500885 LS steps |
| gnp_80_0.5 | 13* | Backtracking | no colouring | 0% | timeout, chi >= 11 | 10.00 | 2540812 nodes |
| gnp_80_0.5 | 13* | GA | 17.80 +- 0.75 (best 16, worst 19) | 100% | hit 0/10 | 10.02 | 322 gen / 34540 evals |
| gnp_80_0.5 | 13* | MA | 13.60 +- 0.49 (best 13, worst 14) | 100% | hit 4/10 | 10.03 | 170 gen / 20070 evals + 161112 LS steps |

chi (ref): published chromatic number; `*` = no published value, best colouring found by any run (an upper bound only). hit = runs that reached the reference. All colourings were checked by the shared validator.
