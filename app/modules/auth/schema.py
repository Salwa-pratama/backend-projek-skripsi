"""Schema validasi & serialisasi modul auth."""

from marshmallow import Schema, ValidationError, fields, pre_load, validate, validates_schema

from ...common.responses import envelope

NPM_PATTERN = r"^\d{8,12}$"


class RegisterSchema(Schema):
    npm = fields.String(
        required=True,
        validate=[
            validate.Length(min=8, max=12),
            validate.Regexp(NPM_PATTERN, error="NPM harus 8-12 digit angka."),
        ],
    )
    email = fields.Email(required=True)
    name = fields.String(
        required=True,
        validate=validate.Length(min=2, max=120),
    )
    kelas = fields.String(
        required=True,
        validate=validate.Length(min=1, max=50),
    )
    password = fields.String(
        required=True,
        load_only=True,
        validate=validate.Length(min=8, max=128),
    )

    @pre_load
    def strip_strings(self, data, **kwargs):
        if not isinstance(data, dict):
            return data
        cleaned = dict(data)
        for key in ("npm", "email", "name", "kelas"):
            if isinstance(cleaned.get(key), str):
                cleaned[key] = cleaned[key].strip()
        return cleaned


class LoginSchema(Schema):
    """Login menerima `identifier` (email atau NPM), atau `email`/`npm` eksplisit."""

    identifier = fields.String(load_default=None, validate=validate.Length(max=255))
    email = fields.Email(load_default=None)
    npm = fields.String(load_default=None, validate=validate.Length(max=20))
    password = fields.String(required=True, load_only=True)

    @validates_schema
    def require_identifier(self, data, **kwargs):
        if not any(data.get(key) for key in ("identifier", "email", "npm")):
            raise ValidationError("Isi email atau NPM.", "identifier")


class UserSchema(Schema):
    id = fields.Integer()
    npm = fields.String()
    email = fields.Email()
    name = fields.String()
    kelas = fields.String()
    role = fields.String()
    created_at = fields.String()


class TokenSchema(Schema):
    access_token = fields.String()
    refresh_token = fields.String()
    token_type = fields.String()
    expires_in = fields.Integer()
    user = fields.Nested(UserSchema)


AuthEnvelope = envelope("Auth", TokenSchema)
MeEnvelope = envelope("Me", UserSchema)
