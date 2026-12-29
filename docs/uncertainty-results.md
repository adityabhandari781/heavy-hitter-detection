# Held-out research results

Each mean averages the seed-level means. SD is the sample standard deviation across seeds. Threshold F1 is undefined when both true and estimated sets are empty. Peak memory includes sampled snapshot and scratch for approximate methods. Exact counting is the unbounded oracle.

[Interactive accuracy and memory plot](uncertainty-memory-accuracy.html)

## 128 KiB allowance

|Workload|Method|Threshold F1|Top-10 precision (SD)|State KiB|Sampled peak KiB|Coverage at window end|
|---|---|---:|---:|---:|---:|---:|
|low-skew|adaptive|0.961|0.745 (0.065)|75.5|116.6|N/A|
|low-skew|certified-candidate|0.961|0.385 (0.058)|53.8|113.9|10/20|
|low-skew|certified-fixed|0.961|0.395 (0.048)|54.1|113.9|9/20|
|low-skew|certified-joint|0.961|0.395 (0.048)|53.9|114.7|9/20|
|low-skew|exact|1.000|1.000 (0.000)|172.4|452.3|N/A|
|low-skew|hybrid-256|1.000|0.970 (0.011)|90.1|116.5|N/A|
|low-skew|hybrid-64|0.961|0.395 (0.048)|53.7|60.7|N/A|
|low-skew|space-saving-128|0.995|0.675 (0.056)|25.0|37.9|N/A|
|low-skew|space-saving-256|1.000|0.900 (0.025)|49.3|75.2|N/A|
|low-skew|space-saving-32|0.079|0.225 (0.047)|6.7|12.4|N/A|
|low-skew|space-saving-64|0.067|0.390 (0.038)|12.8|19.5|N/A|
|mixed-shift|adaptive|1.000|0.100 (0.031)|75.5|115.4|N/A|
|mixed-shift|certified-candidate|1.000|0.075 (0.031)|51.2|113.3|20/20|
|mixed-shift|certified-fixed|1.000|0.070 (0.021)|54.2|113.3|20/20|
|mixed-shift|certified-joint|1.000|0.070 (0.021)|45.0|114.1|20/20|
|mixed-shift|exact|1.000|1.000 (0.000)|280.9|504.6|N/A|
|mixed-shift|hybrid-256|1.000|0.100 (0.040)|90.8|115.3|N/A|
|mixed-shift|hybrid-64|1.000|0.075 (0.018)|53.7|60.2|N/A|
|mixed-shift|space-saving-128|1.000|0.055 (0.011)|25.3|37.5|N/A|
|mixed-shift|space-saving-256|1.000|0.055 (0.011)|49.9|74.3|N/A|
|mixed-shift|space-saving-32|0.030|0.060 (0.014)|6.8|12.4|N/A|
|mixed-shift|space-saving-64|0.015|0.070 (0.011)|12.9|19.3|N/A|
|near-threshold|adaptive|1.000|0.090 (0.014)|75.5|115.5|N/A|
|near-threshold|certified-candidate|0.750|0.040 (0.014)|51.2|113.6|16/20|
|near-threshold|certified-fixed|1.000|0.055 (0.027)|54.2|113.6|19/20|
|near-threshold|certified-joint|0.800|0.055 (0.027)|45.0|114.4|17/20|
|near-threshold|exact|1.000|1.000 (0.000)|241.7|505.1|N/A|
|near-threshold|hybrid-256|1.000|0.140 (0.042)|90.9|116.6|N/A|
|near-threshold|hybrid-64|1.000|0.055 (0.027)|53.7|60.5|N/A|
|near-threshold|space-saving-128|1.000|0.040 (0.014)|25.3|37.9|N/A|
|near-threshold|space-saving-256|1.000|0.040 (0.014)|50.1|75.6|N/A|
|near-threshold|space-saving-32|0.009|0.010 (0.014)|6.8|12.4|N/A|
|near-threshold|space-saving-64|0.006|0.025 (0.018)|12.9|19.4|N/A|
|pilot|adaptive|1.000|1.000 (0.000)|81.8|119.7|N/A|
|pilot|certified-candidate|0.979|0.971 (0.008)|53.1|115.8|81/100|
|pilot|certified-fixed|1.000|1.000 (0.000)|54.2|115.8|100/100|
|pilot|certified-joint|0.998|0.999 (0.002)|47.0|116.6|97/100|
|pilot|exact|1.000|1.000 (0.000)|59.5|124.1|N/A|
|pilot|hybrid-256|1.000|1.000 (0.000)|88.6|119.5|N/A|
|pilot|hybrid-64|1.000|1.000 (0.000)|53.8|62.3|N/A|
|pilot|space-saving-128|1.000|1.000 (0.000)|24.9|39.8|N/A|
|pilot|space-saving-256|1.000|1.000 (0.000)|47.8|78.3|N/A|
|pilot|space-saving-32|0.431|0.858 (0.016)|6.7|11.0|N/A|
|pilot|space-saving-64|0.990|0.999 (0.002)|12.9|20.9|N/A|
|uniform|adaptive|N/A|0.065 (0.014)|75.5|115.4|N/A|
|uniform|certified-candidate|N/A|0.020 (0.021)|51.2|113.6|20/20|
|uniform|certified-fixed|N/A|0.030 (0.027)|54.2|113.6|20/20|
|uniform|certified-joint|N/A|0.030 (0.027)|45.0|114.4|20/20|
|uniform|exact|N/A|1.000 (0.000)|242.2|505.1|N/A|
|uniform|hybrid-256|N/A|0.115 (0.042)|90.9|116.6|N/A|
|uniform|hybrid-64|N/A|0.030 (0.027)|53.7|60.5|N/A|
|uniform|space-saving-128|N/A|0.015 (0.014)|25.3|37.9|N/A|
|uniform|space-saving-256|N/A|0.015 (0.014)|50.1|75.6|N/A|
|uniform|space-saving-32|0.000|0.010 (0.014)|6.8|12.4|N/A|
|uniform|space-saving-64|0.000|0.010 (0.014)|12.9|19.4|N/A|

## 256 KiB allowance

|Workload|Method|Threshold F1|Top-10 precision (SD)|State KiB|Sampled peak KiB|Coverage at window end|
|---|---|---:|---:|---:|---:|---:|
|low-skew|adaptive|0.961|0.755 (0.067)|87.3|191.1|N/A|
|low-skew|certified-candidate|0.961|0.565 (0.093)|63.6|183.4|15/20|
|low-skew|certified-fixed|0.961|0.395 (0.048)|54.3|114.1|9/20|
|low-skew|certified-joint|0.961|0.490 (0.072)|88.9|226.5|11/20|
|low-skew|exact|1.000|1.000 (0.000)|172.4|452.3|N/A|
|low-skew|hybrid-512|1.000|1.000 (0.000)|137.4|190.9|N/A|
|low-skew|hybrid-64|0.961|0.395 (0.048)|53.7|60.7|N/A|
|low-skew|space-saving-128|0.995|0.675 (0.056)|25.0|37.9|N/A|
|low-skew|space-saving-32|0.079|0.225 (0.047)|6.7|12.4|N/A|
|low-skew|space-saving-512|1.000|0.995 (0.011)|96.6|149.8|N/A|
|low-skew|space-saving-64|0.067|0.390 (0.038)|12.8|19.5|N/A|
|mixed-shift|adaptive|1.000|0.105 (0.033)|87.5|189.0|N/A|
|mixed-shift|certified-candidate|1.000|0.075 (0.031)|51.4|113.5|20/20|
|mixed-shift|certified-fixed|1.000|0.070 (0.021)|54.4|113.5|20/20|
|mixed-shift|certified-joint|1.000|0.070 (0.021)|45.9|115.1|20/20|
|mixed-shift|exact|1.000|1.000 (0.000)|280.9|504.6|N/A|
|mixed-shift|hybrid-512|1.000|0.125 (0.035)|138.8|188.8|N/A|
|mixed-shift|hybrid-64|1.000|0.075 (0.018)|53.7|60.2|N/A|
|mixed-shift|space-saving-128|1.000|0.055 (0.011)|25.3|37.5|N/A|
|mixed-shift|space-saving-32|0.030|0.060 (0.014)|6.8|12.4|N/A|
|mixed-shift|space-saving-512|1.000|0.055 (0.011)|98.0|147.9|N/A|
|mixed-shift|space-saving-64|0.015|0.070 (0.011)|12.9|19.3|N/A|
|near-threshold|adaptive|1.000|0.095 (0.021)|87.6|189.1|N/A|
|near-threshold|certified-candidate|0.750|0.040 (0.014)|51.4|113.8|16/20|
|near-threshold|certified-fixed|1.000|0.055 (0.027)|54.4|113.8|19/20|
|near-threshold|certified-joint|0.800|0.055 (0.027)|46.0|115.3|17/20|
|near-threshold|exact|1.000|1.000 (0.000)|241.7|505.1|N/A|
|near-threshold|hybrid-512|1.000|0.215 (0.038)|139.5|193.1|N/A|
|near-threshold|hybrid-64|1.000|0.055 (0.027)|53.7|60.5|N/A|
|near-threshold|space-saving-128|1.000|0.040 (0.014)|25.3|37.9|N/A|
|near-threshold|space-saving-32|0.009|0.010 (0.014)|6.8|12.4|N/A|
|near-threshold|space-saving-512|1.000|0.040 (0.014)|98.7|152.1|N/A|
|near-threshold|space-saving-64|0.006|0.025 (0.018)|12.9|19.4|N/A|
|pilot|adaptive|1.000|1.000 (0.000)|98.2|195.6|N/A|
|pilot|certified-candidate|0.985|0.982 (0.010)|58.1|139.3|88/100|
|pilot|certified-fixed|1.000|1.000 (0.000)|54.4|116.0|100/100|
|pilot|certified-joint|0.997|0.998 (0.004)|66.3|228.6|96/100|
|pilot|exact|1.000|1.000 (0.000)|59.5|124.1|N/A|
|pilot|hybrid-512|1.000|1.000 (0.000)|128.8|195.4|N/A|
|pilot|hybrid-64|1.000|1.000 (0.000)|53.8|62.3|N/A|
|pilot|space-saving-128|1.000|1.000 (0.000)|24.9|39.8|N/A|
|pilot|space-saving-32|0.431|0.858 (0.016)|6.7|11.0|N/A|
|pilot|space-saving-512|1.000|1.000 (0.000)|88.0|154.4|N/A|
|pilot|space-saving-64|0.990|0.999 (0.002)|12.9|20.9|N/A|
|uniform|adaptive|N/A|0.080 (0.021)|87.6|189.0|N/A|
|uniform|certified-candidate|N/A|0.020 (0.021)|51.4|113.8|20/20|
|uniform|certified-fixed|N/A|0.030 (0.027)|54.4|113.8|20/20|
|uniform|certified-joint|N/A|0.030 (0.027)|45.9|115.3|20/20|
|uniform|exact|N/A|1.000 (0.000)|242.2|505.1|N/A|
|uniform|hybrid-512|N/A|0.200 (0.035)|139.5|193.1|N/A|
|uniform|hybrid-64|N/A|0.030 (0.027)|53.7|60.5|N/A|
|uniform|space-saving-128|N/A|0.015 (0.014)|25.3|37.9|N/A|
|uniform|space-saving-32|0.000|0.010 (0.014)|6.8|12.4|N/A|
|uniform|space-saving-512|N/A|0.015 (0.014)|98.7|152.1|N/A|
|uniform|space-saving-64|0.000|0.010 (0.014)|12.9|19.4|N/A|

## 1024 KiB allowance

|Workload|Method|Threshold F1|Top-10 precision (SD)|State KiB|Sampled peak KiB|Coverage at window end|
|---|---|---:|---:|---:|---:|---:|
|low-skew|adaptive|0.961|0.755 (0.067)|87.3|191.1|N/A|
|low-skew|certified-candidate|0.961|0.565 (0.093)|63.7|183.5|15/20|
|low-skew|certified-fixed|0.961|0.395 (0.048)|54.4|114.2|9/20|
|low-skew|certified-joint|0.961|0.490 (0.072)|89.1|226.7|11/20|
|low-skew|exact|1.000|1.000 (0.000)|172.4|452.3|N/A|
|low-skew|hybrid-512|1.000|1.000 (0.000)|137.4|190.9|N/A|
|low-skew|hybrid-64|0.961|0.395 (0.048)|53.7|60.7|N/A|
|low-skew|space-saving-128|0.995|0.675 (0.056)|25.0|37.9|N/A|
|low-skew|space-saving-32|0.079|0.225 (0.047)|6.7|12.4|N/A|
|low-skew|space-saving-512|1.000|0.995 (0.011)|96.6|149.8|N/A|
|low-skew|space-saving-64|0.067|0.390 (0.038)|12.8|19.5|N/A|
|mixed-shift|adaptive|1.000|0.105 (0.033)|87.5|189.0|N/A|
|mixed-shift|certified-candidate|1.000|0.075 (0.031)|51.5|113.7|20/20|
|mixed-shift|certified-fixed|1.000|0.070 (0.021)|54.5|113.7|20/20|
|mixed-shift|certified-joint|1.000|0.070 (0.021)|46.2|115.3|20/20|
|mixed-shift|exact|1.000|1.000 (0.000)|280.9|504.6|N/A|
|mixed-shift|hybrid-512|1.000|0.125 (0.035)|138.8|188.8|N/A|
|mixed-shift|hybrid-64|1.000|0.075 (0.018)|53.7|60.2|N/A|
|mixed-shift|space-saving-128|1.000|0.055 (0.011)|25.3|37.5|N/A|
|mixed-shift|space-saving-32|0.030|0.060 (0.014)|6.8|12.4|N/A|
|mixed-shift|space-saving-512|1.000|0.055 (0.011)|98.0|147.9|N/A|
|mixed-shift|space-saving-64|0.015|0.070 (0.011)|12.9|19.3|N/A|
|near-threshold|adaptive|1.000|0.095 (0.021)|87.6|189.1|N/A|
|near-threshold|certified-candidate|0.750|0.040 (0.014)|51.5|113.9|16/20|
|near-threshold|certified-fixed|1.000|0.055 (0.027)|54.5|113.9|19/20|
|near-threshold|certified-joint|0.800|0.055 (0.027)|46.2|115.6|17/20|
|near-threshold|exact|1.000|1.000 (0.000)|241.7|505.1|N/A|
|near-threshold|hybrid-512|1.000|0.215 (0.038)|139.5|193.1|N/A|
|near-threshold|hybrid-64|1.000|0.055 (0.027)|53.7|60.5|N/A|
|near-threshold|space-saving-128|1.000|0.040 (0.014)|25.3|37.9|N/A|
|near-threshold|space-saving-32|0.009|0.010 (0.014)|6.8|12.4|N/A|
|near-threshold|space-saving-512|1.000|0.040 (0.014)|98.7|152.1|N/A|
|near-threshold|space-saving-64|0.006|0.025 (0.018)|12.9|19.4|N/A|
|pilot|adaptive|1.000|1.000 (0.000)|98.2|195.6|N/A|
|pilot|certified-candidate|0.985|0.982 (0.010)|58.2|139.4|88/100|
|pilot|certified-fixed|1.000|1.000 (0.000)|54.6|116.1|100/100|
|pilot|certified-joint|0.997|0.998 (0.004)|65.3|269.7|96/100|
|pilot|exact|1.000|1.000 (0.000)|59.5|124.1|N/A|
|pilot|hybrid-512|1.000|1.000 (0.000)|128.8|195.4|N/A|
|pilot|hybrid-64|1.000|1.000 (0.000)|53.8|62.3|N/A|
|pilot|space-saving-128|1.000|1.000 (0.000)|24.9|39.8|N/A|
|pilot|space-saving-32|0.431|0.858 (0.016)|6.7|11.0|N/A|
|pilot|space-saving-512|1.000|1.000 (0.000)|88.0|154.4|N/A|
|pilot|space-saving-64|0.990|0.999 (0.002)|12.9|20.9|N/A|
|uniform|adaptive|N/A|0.080 (0.021)|87.6|189.0|N/A|
|uniform|certified-candidate|N/A|0.020 (0.021)|51.5|113.9|20/20|
|uniform|certified-fixed|N/A|0.030 (0.027)|54.5|113.9|20/20|
|uniform|certified-joint|N/A|0.030 (0.027)|46.2|115.6|20/20|
|uniform|exact|N/A|1.000 (0.000)|242.2|505.1|N/A|
|uniform|hybrid-512|N/A|0.200 (0.035)|139.5|193.1|N/A|
|uniform|hybrid-64|N/A|0.030 (0.027)|53.7|60.5|N/A|
|uniform|space-saving-128|N/A|0.015 (0.014)|25.3|37.9|N/A|
|uniform|space-saving-32|0.000|0.010 (0.014)|6.8|12.4|N/A|
|uniform|space-saving-512|N/A|0.015 (0.014)|98.7|152.1|N/A|
|uniform|space-saving-64|0.000|0.010 (0.014)|12.9|19.4|N/A|

## Certificate ablation and cost

|Budget KiB|Workload|Fixed certified heap/raw/residual final windows|Joint exact-set windows|Joint coverage at all snapshots|Joint update/s|Joint snapshot ms|Joint decision µs|
|---:|---|---|---|---|---:|---:|---:|
|128|low-skew|0/0/9 of 20|6/20|958/2000|219011|0.653|18.7|
|128|mixed-shift|0/10/20 of 20|20/20|1958/2000|238176|0.467|15.5|
|128|near-threshold|0/16/19 of 20|15/20|1732/2000|236028|0.467|15.8|
|128|pilot|100/100/100 of 100|59/100|9698/10000|270779|0.613|18.8|
|128|uniform|0/20/20 of 20|20/20|1953/2000|176001|0.731|23.1|
|256|low-skew|0/0/9 of 20|10/20|1177/2000|244982|0.808|17.4|
|256|mixed-shift|0/10/20 of 20|20/20|1958/2000|242041|0.476|16.1|
|256|near-threshold|0/16/19 of 20|15/20|1732/2000|239023|0.479|15.1|
|256|pilot|100/100/100 of 100|73/100|9600/10000|212020|1.234|30.2|
|256|uniform|0/20/20 of 20|20/20|1953/2000|235061|0.487|15.8|
|1024|low-skew|0/0/9 of 20|10/20|1177/2000|259376|0.804|16.6|
|1024|mixed-shift|0/10/20 of 20|20/20|1958/2000|255635|0.468|15.8|
|1024|near-threshold|0/16/19 of 20|15/20|1732/2000|252648|0.463|14.4|
|1024|pilot|100/100/100 of 100|75/100|9600/10000|334936|0.670|16.6|
|1024|uniform|0/20/20 of 20|20/20|1953/2000|253935|0.470|14.9|
