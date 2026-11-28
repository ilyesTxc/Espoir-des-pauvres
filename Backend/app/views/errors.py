"""Show the errors of a service on the form that sent the data."""

from django.core.exceptions import ValidationError


def show_errors(form, error, *, fields: dict | None = None) -> None:
    """Put a service error on `form`: Django's ValidationError per field when the form has the
    field (`fields` renames a service name to a form field), otherwise at the top of the form."""
    fields = fields or {}
    if isinstance(error, ValidationError) and hasattr(error, "error_dict"):
        for name, messages in error.message_dict.items():
            target = fields.get(name, name)
            if target in form.fields:
                form.add_error(target, messages)
            else:
                form.add_error(None, [f"{name} : {message}" for message in messages])
    elif isinstance(error, ValidationError):
        form.add_error(None, error.messages)
    else:
        form.add_error(None, str(error))
