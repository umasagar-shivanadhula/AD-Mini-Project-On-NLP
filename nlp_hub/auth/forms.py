"""Server-side validation for the account forms. FlaskForm adds CSRF."""
from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField, ValidationError
from wtforms.validators import DataRequired, EqualTo, Length, Regexp

from ..models import User

USERNAME_MIN, USERNAME_MAX = 3, 30
PASSWORD_MIN, PASSWORD_MAX = 8, 128


def _normalize(value):
    return User.normalize_username(value) if value else value


class LoginForm(FlaskForm):
    username = StringField(
        "Username", filters=[_normalize],
        validators=[DataRequired("Enter your username."),
                    Length(max=USERNAME_MAX, message="That username is too long.")])
    password = PasswordField(
        "Password",
        validators=[DataRequired("Enter your password."),
                    Length(max=PASSWORD_MAX, message="That password is too long.")])
    submit = SubmitField("Log in")


class RegisterForm(FlaskForm):
    username = StringField(
        "Username", filters=[_normalize],
        validators=[
            DataRequired("Choose a username."),
            Length(USERNAME_MIN, USERNAME_MAX,
                   "Use %(min)d to %(max)d characters."),
            Regexp(r"[a-z0-9_.-]+\Z",
                   message="Use only letters, numbers, dots, hyphens and underscores."),
        ])
    password = PasswordField(
        "Password",
        validators=[DataRequired("Choose a password."),
                    Length(PASSWORD_MIN, PASSWORD_MAX,
                           "Use %(min)d to %(max)d characters.")])
    confirm = PasswordField(
        "Confirm password",
        validators=[DataRequired("Enter the password again."),
                    EqualTo("password", "The passwords do not match.")])
    submit = SubmitField("Create account")

    def validate_username(self, field):
        if field.data and User.find_by_username(field.data):
            raise ValidationError("That username is taken.")
