from datetime import datetime

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework.response import Response

CAMPOS_USUARIO = ["first_name", "last_name", "email", "password"]


def campos_faltantes(data, campos):
    return [c for c in campos if data.get(c) in (None, "")]


def respuesta_faltantes(data, campos):
    # Devuelve un 400 con los campos que faltan, o None si todo viene completo
    faltan = campos_faltantes(data, campos)
    if faltan:
        return Response(
            {"message": "Faltan campos obligatorios: " + ", ".join(faltan)}, 400
        )
    return None


def a_fecha(valor):
    # Convierte "2000-01-01" o ISO 8601 a datetime con zona horaria.
    # Lanza ValueError si la fecha es inválida
    if valor in (None, ""):
        return None
    fecha = parse_datetime(str(valor))
    if fecha is None:
        solo_fecha = parse_date(str(valor))
        if solo_fecha is None:
            raise ValueError("Fecha inválida: " + str(valor))
        fecha = datetime.combine(solo_fecha, datetime.min.time())
    if timezone.is_naive(fecha):
        fecha = timezone.make_aware(fecha)
    return fecha


def mayusculas(valor):
    return valor.upper() if isinstance(valor, str) else valor


# ---------------------------------------------------------------
# Funciones nuevas para editar y eliminar (PUT, PATCH y DELETE)
# ---------------------------------------------------------------


def a_entero(valor):
    # Convierte a entero; regresa None si el valor falta o no es un número
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def id_de_peticion(request):
    # El id puede venir en la URL (?id=1) o dentro del cuerpo de la petición
    valor = request.query_params.get("id") or request.data.get("id")
    return a_entero(valor)


def respuesta_sin_id():
    return Response({"message": "Falta el id o no es válido"}, 400)


def es_administrador(user):
    return user.groups.filter(name="administrador").exists()


def puede_gestionar(user, id_usuario_dueno):
    # El administrador puede gestionar a cualquiera; los demás solo su propio registro
    return es_administrador(user) or user.id == id_usuario_dueno


def respuesta_sin_permiso():
    return Response({"message": "No tienes permiso para realizar esta acción"}, 403)


def respuesta_edad_invalida(data):
    # Devuelve un 400 si la edad viene y no es un número; evita un error 500 al guardar
    edad = data.get("edad")
    if edad not in (None, "") and a_entero(edad) is None:
        return Response({"message": "La edad debe ser un número"}, 400)
    return None


def aplicar_campos(objeto, data, campos):
    # Asigna al objeto solo los campos que llegaron en la petición ("" se guarda como vacío)
    for campo in campos:
        if campo in data:
            valor = data.get(campo)
            setattr(objeto, campo, None if valor == "" else valor)


# ---------------------------------------------------------------
# Funciones nuevas para las estadísticas (gráficas)
# ---------------------------------------------------------------


def rol_de(user):
    # Nombre del primer grupo del usuario, o None si no tiene grupo
    grupo = user.groups.first()
    return grupo.name if grupo else None


def prohibido(mensaje):
    return Response({"message": mensaje}, 403)
