# CNMF-02: verified shared representation scores

Scorer: frozen Git revision `bf3c226358d83eb8c0032d977a8e89b8f32aec5e`. All eight runs succeeded; four local verified artifacts and four independently digest-checked cloud artifacts. No NMF refit.

Bits denote full-library normalization, log1p, and gene-wise training-SD division. Every bank has 12×30 candidates. Primary policy applies strict density 0.7214; covered populations require at least 9 distinct restarts. Dixit columns are positive one-to-one reference-normalized cosine means for 11 and 17 states, with mean-z and Welch-t signatures; common gene intersection 1,839. Missing values represent an undefined endpoint, not zero.

## Provenance

| Arm | VIPER run | Scores SHA-256 | Consensus SHA-256 |
|---|---|---|---|
| 000 | `01MA83FTAJXNBT7H9GZ2VCZ76H` | `ddd20e38bfadd5b9e2dccf4026a09784b3da161c576a8671269c57aa7bed51dd` | `930554a658237c7ff6499aa79b4046f57950b9237465c405bc96d4026c18c3b8` |
| 001 | `01MA83P1M3HSG4C7WMNTZMQV69` | `ca9fc2af1b82d0ac9d3303f1da08b18a8fa29b53ad6f6bf17fb7761d1950aeb1` | `d77f89860f0419f6b3d556d57ad67308c25116641ab411f0826146c3b554c20f` |
| 010 | `01MA83VC28NN1DA6QYW26AHQMT` | `3faffeceea47fbd9cf03f3aac044d684a8773f04be5bde8f54334b02d2d33fd3` | `4c6ed4773e72b890a697f35693bf0bcadfdd96c2044552f9b9d044760246611b` |
| 011 | `01MA840S9DD46V5PJ8YAM7AW43` | `b23ae03d88fb667527329b69137069d46df5f73e1df72790c1dc7a46f176db1a` | `8d5c874e4daa9dee3b2149ffc57acd6b8da1453e2dce467bdbf20635388d228b` |
| 100 | `01MA83P7KWFBH3XRRST1RSKEV6` | `5157de74242db3ddaeefe8e6608bf9cbdf665a7822e8f9f97edb266cdd3841a2` | `417a26c71defcd7fa479c6e4a819c75a3b8bb31779e34ae3d7861ed8a8693f90` |
| 101 | `01MA83W7JRP9QY9S04CN207AMQ` | `4c79a97e91f6ddb49a43d4f3342092e442f945c873a21beaec52d46ec0240baa` | `2132f8cdd26868c789398baa3e6ea86389273b602074fbc7f87f5814fbd6cff4` |
| 110 | `01MA841FSEF05JC0V0XTM1QG65` | `3b44c5750a8f3fdb9a132f7f491cfd49569d110a3f22d9ccc517e384bfdee690` | `a9fbd5259080b115948fddb371d483612810d0a06472841453eb0e3ccafd4d58` |
| 111 | `01MA846V1ZCY67C80XXMAZGNTV` | `f2e5b77b40a78344662dbe6ff6bf11d5ae93d5cb82ddb8ccc4c433a1e5b301a5` | `76802b362eea04b6eb204f967e51c77be523f8ab1c7ac9eec4e1975f630616e4` |

## Covered clusters

| Arm | Density policy | Clusters | Separation | Consistency | Mean coverage | Positive rate | Dixit 11 mean-z | Dixit 17 mean-z | Dixit 11 Welch | Dixit 17 Welch |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 000 | unfiltered | 25 | 0.677067 | 0.834325 | 0.946667 | 0.999812 | 0.163375 | 0.170049 | 0.186790 | 0.201442 |
| 000 | primary | 20 | 0.724617 | 0.868573 | 0.958333 | 1.000000 | 0.162919 | 0.164805 | 0.182244 | 0.191895 |
| 001 | unfiltered | 25 | 0.496325 | 0.798910 | 0.936667 | 0.998821 | 0.248033 | 0.234926 | 0.265704 | 0.256737 |
| 001 | primary | 20 | 0.548686 | 0.839926 | 0.945833 | 0.998903 | 0.246315 | 0.230138 | 0.262227 | 0.250900 |
| 010 | unfiltered | 17 | 0.335191 | 0.767900 | 0.916667 | 0.998430 | 0.169159 | 0.172240 | 0.192774 | 0.201308 |
| 010 | primary | 18 | 0.322953 | 0.777662 | 0.902778 | 0.995679 | 0.167353 | 0.169196 | 0.190845 | 0.200162 |
| 011 | unfiltered | 22 | 0.283195 | 0.755956 | 0.890152 | 0.994786 | 0.203767 | 0.201356 | 0.224663 | 0.231638 |
| 011 | primary | 21 | 0.301916 | 0.774269 | 0.880952 | 0.995760 | 0.199770 | 0.192357 | 0.222665 | 0.223608 |
| 100 | unfiltered | 21 | 0.731538 | 0.861144 | 0.960317 | 1.000000 | 0.172029 | 0.179849 | 0.193579 | 0.206634 |
| 100 | primary | 21 | 0.760237 | 0.884504 | 0.952381 | 1.000000 | 0.169192 | 0.176783 | 0.190193 | 0.202353 |
| 101 | unfiltered | 25 | 0.510033 | 0.797027 | 0.913333 | 0.998692 | 0.238498 | 0.233798 | 0.255969 | 0.258283 |
| 101 | primary | 23 | 0.532612 | 0.820180 | 0.920290 | 0.998083 | 0.245623 | 0.237916 | 0.261700 | 0.260358 |
| 110 | unfiltered | 24 | 0.310651 | 0.748123 | 0.899306 | 0.994117 | 0.188454 | 0.189533 | 0.209866 | 0.220432 |
| 110 | primary | 17 | 0.355094 | 0.774892 | 0.906863 | 0.999175 | 0.176015 | 0.164910 | 0.198517 | 0.193161 |
| 111 | unfiltered | 19 | 0.262454 | 0.764349 | 0.938596 | 0.993736 | 0.193883 | 0.196986 | 0.213958 | 0.224731 |
| 111 | primary | 21 | 0.279383 | 0.775408 | 0.892857 | 0.996820 | 0.204020 | 0.210721 | 0.227574 | 0.239754 |

## All clusters

| Arm | Density policy | Clusters | Separation | Consistency | Mean coverage | Positive rate | Dixit 11 mean-z | Dixit 17 mean-z | Dixit 11 Welch | Dixit 17 Welch |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 000 | unfiltered | 30 | 0.657981 | 0.800182 | 0.875000 | 0.999610 | 0.163375 | 0.172911 | 0.186790 | 0.204275 |
| 000 | primary | 30 | 0.702808 | 0.846175 | 0.802778 | 1.000000 | 0.176463 | 0.182944 | 0.197641 | 0.211085 |
| 001 | unfiltered | 30 | 0.481388 | 0.774757 | 0.861111 | 0.998181 | 0.248033 | 0.245082 | 0.265704 | 0.264608 |
| 001 | primary | 30 | 0.525502 | undefined | 0.802778 | 0.998517 | 0.252048 | 0.248064 | 0.268881 | 0.269374 |
| 010 | unfiltered | 30 | 0.303228 | 0.737205 | 0.777778 | 0.996412 | 0.174602 | 0.195226 | 0.200722 | 0.226312 |
| 010 | primary | 30 | 0.307989 | 0.759975 | 0.736111 | 0.995668 | 0.179769 | 0.192263 | 0.204050 | 0.221587 |
| 011 | unfiltered | 30 | 0.283436 | 0.757493 | 0.788889 | 0.995007 | 0.224984 | 0.229946 | 0.249786 | 0.259839 |
| 011 | primary | 30 | 0.297857 | 0.766639 | 0.755556 | 0.994444 | 0.218491 | 0.220119 | 0.241018 | 0.248932 |
| 100 | unfiltered | 30 | 0.704825 | 0.810263 | 0.822222 | 1.000000 | 0.179987 | 0.191233 | 0.201613 | 0.220467 |
| 100 | primary | 30 | 0.734662 | 0.839885 | 0.808333 | 1.000000 | 0.176380 | 0.189019 | 0.196621 | 0.216643 |
| 101 | unfiltered | 30 | 0.498567 | 0.787031 | 0.863889 | 0.998348 | 0.249806 | 0.246958 | 0.265459 | 0.268406 |
| 101 | primary | 30 | 0.527457 | 0.813775 | 0.822222 | 0.998030 | 0.249757 | 0.247649 | 0.264319 | 0.266176 |
| 110 | unfiltered | 30 | 0.302652 | 0.739539 | 0.822222 | 0.993790 | 0.199167 | 0.198631 | 0.222764 | 0.228045 |
| 110 | primary | 30 | 0.332191 | 0.758852 | 0.744444 | 0.997146 | 0.199959 | 0.198322 | 0.223609 | 0.228698 |
| 111 | unfiltered | 30 | 0.263632 | 0.760915 | 0.788889 | 0.994329 | 0.214254 | 0.219858 | 0.233959 | 0.244740 |
| 111 | primary | 30 | 0.270199 | 0.764755 | 0.758333 | 0.995775 | 0.217254 | 0.227896 | 0.239004 | 0.255687 |

## Preliminary interpretation

Variance scaling without log1p (001 and 101) improves both external reference endpoints relative to the corresponding unscaled arms. The library-normalized counts-only arm 100 achieves the greatest covered-population internal separation under both density policies. Arm 001 leads covered 11-state mean-z agreement; arm 101 narrowly leads primary covered 17-state agreement. Density screening materially changes cluster retention and sometimes external recovery. These scores support shortlisting 001 and 101 for external representativeness, with 100 as a diagnostically useful high-separation comparator. A definitive selection requires the common-target fidelity and split recovery endpoints. Neither a high separation score nor a high external score alone establishes the best Hopfield representation.
