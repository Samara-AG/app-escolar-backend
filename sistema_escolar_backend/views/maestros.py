from django.db.models import *
from django.db import transaction
from sistema_escolar_backend.serializers import UserSerializer
from sistema_escolar_backend.serializers import *
from sistema_escolar_backend.models import *
from rest_framework import permissions
from rest_framework import generics
from rest_framework import status
from rest_framework.response import Response
from django.contrib.auth.models import Group
from django.shortcuts import get_object_or_404
from django.utils import timezone
from sistema_escolar_backend.views.comun import (
    CAMPOS_USUARIO,
    respuesta_faltantes,
    a_fecha,
    mayusculas,
    aplicar_campos,
    id_de_peticion,
    respuesta_sin_id,
    respuesta_sin_permiso,
    respuesta_edad_invalida,
    puede_gestionar,
)

ROL = "maestro"


class MaestrosAll(generics.CreateAPIView):
    # Obtener todos los maestros
    # Necesita permisos de autenticación de usuario para poder acceder a la petición
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request, *args, **kwargs):
        maestros = Maestros.objects.filter(user__is_active=True).order_by("id")
        lista = MaestroSerializer(maestros, many=True).data
        return Response(lista, 200)


class MaestrosView(generics.CreateAPIView):
    # Permisos por método (sobrescribe el comportamiento default)
    # Verifica que el usuario esté autenticado para las peticiones GET, PUT y DELETE
    def get_permissions(self):
        if self.request.method in ["GET", "PUT", "DELETE"]:
            return [permissions.IsAuthenticated()]
        return []  # POST no requiere autenticación

    # Obtener un maestro por su id: GET /maestros/?id=1
    def get(self, request, *args, **kwargs):
        maestro_id = id_de_peticion(request)
        if maestro_id is None:
            return respuesta_sin_id()
        maestro = get_object_or_404(Maestros, id=maestro_id, user__is_active=True)
        # El administrador puede ver a cualquiera; un maestro solo su propio registro
        if not puede_gestionar(request.user, maestro.user_id):
            return respuesta_sin_permiso()
        return Response(MaestroSerializer(maestro).data, 200)

    # Registrar nuevo usuario maestro
    @transaction.atomic
    def post(self, request, *args, **kwargs):
        user = UserSerializer(data=request.data)
        if user.is_valid():
            error = respuesta_faltantes(request.data, CAMPOS_USUARIO)
            if error:
                return error
            first_name = request.data["first_name"]
            last_name = request.data["last_name"]
            email = request.data["email"]
            password = request.data["password"]
            materias = request.data.get("materias_array", [])
            if not isinstance(materias, list):
                return Response({"message": "materias_array debe ser una lista"}, 400)
            try:
                fecha_nacimiento = a_fecha(request.data.get("fecha_nacimiento"))
            except ValueError as e:
                return Response({"message": str(e)}, 400)
            if User.objects.filter(Q(email=email) | Q(username=email)).exists():
                return Response(
                    {"message": "El usuario " + email + " ya está registrado"}, 400
                )
            user = User.objects.create(
                username=email,
                email=email,
                first_name=first_name,
                last_name=last_name,
                is_active=True,
            )
            user.set_password(password)
            user.save()

            # El rol lo define el servidor, no el cliente
            group, created = Group.objects.get_or_create(name=ROL)
            group.user_set.add(user)
            # Create a profile for the user
            maestro = Maestros.objects.create(
                user=user,
                id_trabajador=request.data.get("id_trabajador"),
                fecha_nacimiento=fecha_nacimiento,
                telefono=request.data.get("telefono"),
                rfc=mayusculas(request.data.get("rfc")),
                cubiculo=request.data.get("cubiculo"),
                edad=request.data.get("edad"),
                area_investigacion=request.data.get("area_investigacion"),
                materias_array=materias,
            )
            return Response({"Maestro creado con ID= ": maestro.id}, 201)
        return Response(user.errors, status=status.HTTP_400_BAD_REQUEST)

    # Actualizar los datos de un maestro: PUT /maestros/ (el id viaja en el cuerpo)
    @transaction.atomic
    def put(self, request, *args, **kwargs):
        maestro_id = id_de_peticion(request)
        if maestro_id is None:
            return respuesta_sin_id()
        maestro = get_object_or_404(Maestros, id=maestro_id, user__is_active=True)
        if not puede_gestionar(request.user, maestro.user_id):
            return respuesta_sin_permiso()
        error = respuesta_faltantes(request.data, ["first_name", "last_name"])
        if error:
            return error
        error = respuesta_edad_invalida(request.data)
        if error:
            return error
        if "materias_array" in request.data and not isinstance(
            request.data["materias_array"], list
        ):
            return Response({"message": "materias_array debe ser una lista"}, 400)
        fecha_nacimiento = maestro.fecha_nacimiento
        if request.data.get("fecha_nacimiento"):
            try:
                fecha_nacimiento = a_fecha(request.data.get("fecha_nacimiento"))
            except ValueError as e:
                return Response({"message": str(e)}, 400)

        # Datos de la cuenta (tabla auth_user); el correo y la contraseña no se modifican aquí
        maestro.user.first_name = request.data["first_name"]
        maestro.user.last_name = request.data["last_name"]
        maestro.user.save()

        # Datos del perfil: solo se cambian los campos que llegan en la petición
        aplicar_campos(
            maestro,
            request.data,
            [
                "id_trabajador",
                "telefono",
                "cubiculo",
                "area_investigacion",
                "edad",
                "materias_array",
            ],
        )
        maestro.fecha_nacimiento = fecha_nacimiento
        if "rfc" in request.data:
            maestro.rfc = mayusculas(request.data.get("rfc"))
        maestro.update = timezone.now()
        maestro.save()
        return Response(
            {"message": "Maestro actualizado correctamente", "id": maestro.id}, 200
        )

    # Eliminar un maestro: DELETE /maestros/?id=1
    @transaction.atomic
    def delete(self, request, *args, **kwargs):
        maestro_id = id_de_peticion(request)
        if maestro_id is None:
            return respuesta_sin_id()
        maestro = get_object_or_404(Maestros, id=maestro_id)
        # El administrador puede eliminar a cualquiera; un maestro solo su propio registro
        if not puede_gestionar(request.user, maestro.user_id):
            return respuesta_sin_permiso()
        # Al borrar la cuenta (User) se borra también el perfil del maestro (CASCADE)
        maestro.user.delete()
        return Response({"message": "Maestro eliminado correctamente"}, 200)
