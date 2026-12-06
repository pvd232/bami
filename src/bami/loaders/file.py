from viper.artifact_values import FileObject


def load(file: FileObject) -> FileObject:
    with file.open():
        pass
    return file
