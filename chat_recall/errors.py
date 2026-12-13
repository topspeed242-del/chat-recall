"""The one error of this package."""


class ToolError(Exception):
    """A refusal or failure. `str()` is for the model, `label` is the short line shown in the chat."""

    def __init__(self, message: str, label: str = "This step did not work") -> None:
        super().__init__(message)
        self.label = label
