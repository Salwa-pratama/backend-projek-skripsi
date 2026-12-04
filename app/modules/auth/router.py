"""Router modul auth."""

from flask_jwt_extended import jwt_required
from flask_smorest import Blueprint

from ...extensions import limiter
from .controller import login, me, refresh, register
from .schema import AuthEnvelope, LoginSchema, MeEnvelope, RegisterSchema

blp = Blueprint("auth", __name__, url_prefix="/auth", description="Autentikasi & profil")


@blp.route("/register", methods=["POST"])
@limiter.limit("5 per minute")
@blp.arguments(RegisterSchema)
@blp.response(201, AuthEnvelope)
def register_view(payload):
    return register(payload)


@blp.route("/login", methods=["POST"])
@limiter.limit("10 per minute")
@blp.arguments(LoginSchema)
@blp.response(200, AuthEnvelope)
def login_view(payload):
    return login(payload)


@blp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
@blp.response(200, AuthEnvelope)
@blp.doc(security=[{"jwt": []}])
def refresh_view():
    return refresh()


@blp.route("/me")
@jwt_required()
@blp.response(200, MeEnvelope)
@blp.doc(security=[{"jwt": []}])
def me_view():
    return me()
