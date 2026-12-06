from viper import execution
from viper.authoring import plan
from viper.runtime import NumPyReproducibilitySpec

from bami.data.atlas import K562_DOWNLOAD

result = execution.run(
    plan(stage=K562_DOWNLOAD, reproducibility=NumPyReproducibilitySpec(framework="numpy"))
)
print(result)
