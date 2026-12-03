+from django.db.models import *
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
    CAMPOS_USUARIO, respuesta_faltantes, a_fecha, mayusculas, aplicar_campos, id_de_peticion,
    respuesta_sin_id, respuesta_sin_permiso, respuesta_edad_invalida, puede_gestionar
)

ROL = "alumno"

class AlumnosAll(generics.CreateAPIView):
    #Obtener todos los alumnos
    permission_classes = (permissions.IsAuthenticated,)
    def get(self, request, *args, **kwargs):
        alumnos = Alumnos.objects.filter(user__is_active=True).order_by("id")
        lista = AlumnoSerializer(alumnos, many=True).data
        return Response(lista, 200)

class AlumnosView(generics.CreateAPIView):
    # Permisos por método (sobrescribe el comportamiento default)
    def get_permissions(self):
        if self.request.method in ['GET', 'PUT', 'DELETE']:
            return [permissions.IsAuthenticated()]
        return []  # POST no requiere autenticación

    # Obtener un alumno por su id: GET /alumnos/?id=1
    def get(self, request, *args, **kwargs):
        alumno_id = id_de_peticion(request)
        if alumno_id is None:
            return respuesta_sin_id()
        alumno = get_object_or_404(Alumnos, id=alumno_id, user__is_active=True)
        # El administrador puede ver a cualquiera; un alumno solo su propio registro
        if not puede_gestionar(request.user, alumno.user_id):
            return respuesta_sin_permiso()
        return Response(AlumnoSerializer(alumno).data, 200)

    #Registrar nuevo usuario alumno
    @transaction.atomic
    def post(self, request, *args, **kwargs):
        user = UserSerializer(data=request.data)
        if user.is_valid():
            error = respuesta_faltantes(request.data, CAMPOS_USUARIO)
            if error:
                return error
            first_name = request.data['first_name']
            last_name = request.data['last_name']
            email = request.data['email']
            password = request.data['password']
            try:
                fecha_nacimiento = a_fecha(request.data.get("fecha_nacimiento"))
            except ValueError as e:
                return Response({"message": str(e)}, 400)
            if User.objects.filter(Q(email=email) | Q(username=email)).exists():
                return Response({"message":"El usuario "+email+" ya está registrado"},400)
            user = User.objects.create( username = email,
                                        email = email,
                                        first_name = first_name,
                                        last_name = last_name,
                                        is_active = True)
            user.set_password(password)
            user.save()

            # El rol lo define el servidor, no el cliente
            group, created = Group.objects.get_or_create(name=ROL)
            group.user_set.add(user)

            alumno = Alumnos.objects.create(user=user,
                                            matricula= request.data.get("matricula"),
                                            curp= mayusculas(request.data.get("curp")),
                                            rfc= mayusculas(request.data.get("rfc")),
                                            fecha_nacimiento= fecha_nacimiento,
                                            edad= request.data.get("edad"),
                                            telefono= request.data.get("telefono"),
                                            ocupacion= request.data.get("ocupacion"))
            return Response({"Alumno creado con ID= ": alumno.id }, 201)
        return Response(user.errors, status=status.HTTP_400_BAD_REQUEST)

    # Actualizar los datos de un alumno: PUT /alumnos/ (el id viaja en el cuerpo)
    @transaction.atomic
    def put(self, request, *args, **kwargs):
        alumno_id = id_de_peticion(request)
        if alumno_id is None:
            return respuesta_sin_id()
        alumno = get_object_or_404(Alumnos, id=alumno_id, user__is_active=True)
        if not puede_gestionar(request.user, alumno.user_id):
            return respuesta_sin_permiso()
        error = respuesta_faltantes(request.data, ["first_name", "last_name"])
        if error:
            return error
        error = respuesta_edad_invalida(request.data)
        if error:
            return error
        fecha_nacimiento = alumno.fecha_nacimiento
        if request.data.get("fecha_nacimiento"):
            try:
                fecha_nacimiento = a_fecha(request.data.get("fecha_nacimiento"))
            except ValueError as e:
                return Response({"message": str(e)}, 400)

        # Datos de la cuenta (tabla auth_user); el correo y la contraseña no se modifican aquí
        alumno.user.first_name = request.data["first_name"]
        alumno.user.last_name = request.data["last_name"]
        alumno.user.save()

        # Datos del perfil: solo se cambian los campos que llegan en la petición
        aplicar_campos(alumno, request.data, ["matricula", "edad", "telefono", "ocupacion"])
        alumno.fecha_nacimiento = fecha_nacimiento
        if "curp" in request.data:
            alumno.curp = mayusculas(request.data.get("curp"))
        if "rfc" in request.data:
            alumno.rfc = mayusculas(request.data.get("rfc"))
        alumno.update = timezone.now()
        alumno.save()
        return Response({"message": "Alumno actualizado correctamente", "id": alumno.id}, 200)

    # Eliminar un alumno: DELETE /alumnos/?id=1
    @transaction.atomic
    def delete(self, request, *args, **kwargs):
        alumno_id = id_de_peticion(request)
        if alumno_id is None:
            return respuesta_sin_id()
        alumno = get_object_or_404(Alumnos, id=alumno_id)
        # El administrador puede eliminar a cualquiera; un alumno solo su propio registro
        if not puede_gestionar(request.user, alumno.user_id):
            return respuesta_sin_permiso()
        # Al borrar la cuenta (User) se borra también el perfil del alumno (CASCADE)
        alumno.user.delete()
        return Response({"message": "Alumno eliminado correctamente"}, 200)