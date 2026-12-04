from viper import execution
from viper.authoring import plan
from viper.references import GitFileRef
from viper.repository import read_source
from viper.runtime import LocalEnvSpec, observe_python_env

from bami.data.atlas import K562_DOWNLOAD

source = read_source()

environment = LocalEnvSpec(
    lockfile=GitFileRef(
        repository=source.repository,
        commit=source.commit,
        path="uv.lock",
    ),
    python_env=observe_python_env(),
)

run = plan(
    stage=K562_DOWNLOAD,
    source=source,
    env=environment
)

result = execution.run(run)
print(result)