"""Compile and kernel-replay the checker from VIPER-bound Lean sources."""

from pathlib import Path
from tempfile import TemporaryDirectory

from viper._lean_replay import verify
from viper.config import BuildConfig
from viper.stages import StageContext, build

LEAN_FILES = {
    "lean_toolchain": "lean-toolchain",
    "lean_lakefile": "lakefile.toml",
    "lean_annotations": "Bami/Annotations.lean",
    "lean_catalog": "Bami/GeneCatalog.lean",
    "lean_check": "Bami/AnnotationCheck.lean",
    "lean_sources": "Bami/AnnotationSources.lean",
    "lean_main": "VerifyAnnotations.lean",
}


@build(config=BuildConfig)
def build_annotation_checker(context: StageContext[BuildConfig]) -> None:
    """Publish the executable only after VIPER replays all checker modules.

    Each Lean file and the toolchain declaration is an explicit stage input.
    The compiler builds in a fresh directory, independent of previous caches.
    """
    with TemporaryDirectory(prefix="bami-annotation-lean-") as directory:
        project = Path(directory)
        for name, relative in LEAN_FILES.items():
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(context.input_file(name).read_bytes())
        verify(
            project,
            [
                "Bami.Annotations",
                "Bami.GeneCatalog",
                "Bami.AnnotationCheck",
                "Bami.AnnotationSources",
                "VerifyAnnotations",
            ],
            targets=("verifyAnnotations",),
            verbose=True,
        )
        context.outputs["annotation_checker"].write_bytes(
            (project / ".lake/build/bin/verifyAnnotations").read_bytes()
        )
