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
    CAMPOS_USUARIO, respuesta_faltantes, mayusculas, aplicar_campos, id_de_peticion,
    respuesta_sin_id, respuesta_sin_permiso, respuesta_edad_invalida, es_administrador
)

ROL = "administrador"

class AdminAll(generics.CreateAPIView):
    #Esta función es esencial para todo donde se requiera autorización de inicio de sesión (token)
    permission_classes = (permissions.IsAuthenticated,)
    # Invocamos la petición GET para obtener todos los administradores
    def get(self, request, *args, **kwargs):
        admin = Administradores.objects.filter(user__is_active = True).order_by("id")
        lista = AdminSerializer(admin, many=True).data
        return Response(lista, 200)

class AdminView(generics.CreateAPIView):
    # Permisos por método (sobrescribe el comportamiento default)
    # Verifica que el usuario esté autenticado para las peticiones GET, PUT, PATCH y DELETE
    def get_permissions(self):
        if self.request.method in ['GET', 'PUT', 'PATCH', 'DELETE']:
            return [permissions.IsAuthenticated()]
        return []  # POST no requiere autenticación

    # Obtener un administrador por su id: GET /admin/?id=1
    def get(self, request, *args, **kwargs):
        if not es_administrador(request.user):
            return respuesta_sin_permiso()
        admin_id = id_de_peticion(request)
        if admin_id is None:
            return respuesta_sin_id()
        admin = get_object_or_404(Administradores, id=admin_id, user__is_active=True)
        return Response(AdminSerializer(admin).data, 200)

    #Registrar nuevo usuario
    @transaction.atomic
    def post(self, request, *args, **kwargs):

        # Serializamos los datos de autenticación del administrador para volverlo de nuevo JSON
        user = UserSerializer(data=request.data)
        
        if user.is_valid():
            error = respuesta_faltantes(request.data, CAMPOS_USUARIO)
            if error:
                return error
            #Grabar datos del usuario --- esto va en la tabla authUser
            first_name = request.data['first_name']
            last_name = request.data['last_name']
            email = request.data['email']
            password = request.data['password']
            #Valida si existe el usuario o bien el email registrado
            if User.objects.filter(Q(email=email) | Q(username=email)).exists():
                return Response({"message":"El usuario "+email+" ya está registrado"},400)

            #Función para mandar a registrar a la BD
            user = User.objects.create( username = email,
                                        email = email,
                                        first_name = first_name,
                                        last_name = last_name,
                                        is_active = True)

            #Cifrar la contraseña
            user.set_password(password)
            user.save()

            #Se guarda en la BD el rol -> Administrador (lo define el servidor, no el cliente)
            group, created = Group.objects.get_or_create(name=ROL)
            group.user_set.add(user)

            #Almacenar los datos adicionales del administrador
            admin = Administradores.objects.create(user=user,
                                            clave_admin= request.data.get("clave_admin"),
                                            telefono= request.data.get("telefono"),
                                            rfc= mayusculas(request.data.get("rfc")),
                                            edad= request.data.get("edad"),
                                            ocupacion= request.data.get("ocupacion"))

            return Response({"Administrador creado correctamente": admin.id }, 201)

        return Response(user.errors, status=status.HTTP_400_BAD_REQUEST)

    # Actualizar los datos de un administrador: PUT /admin/ (el id viaja en el cuerpo)
    @transaction.atomic
    def put(self, request, *args, **kwargs):
        if not es_administrador(request.user):
            return respuesta_sin_permiso()
        admin_id = id_de_peticion(request)
        if admin_id is None:
            return respuesta_sin_id()
        error = respuesta_faltantes(request.data, ["first_name", "last_name"])
        if error:
            return error
        error = respuesta_edad_invalida(request.data)
        if error:
            return error
        admin = get_object_or_404(Administradores, id=admin_id, user__is_active=True)

        # Datos de la cuenta (tabla auth_user); el correo y la contraseña no se modifican aquí
        admin.user.first_name = request.data["first_name"]
        admin.user.last_name = request.data["last_name"]
        admin.user.save()

        # Datos del perfil: solo se cambian los campos que llegan en la petición
        aplicar_campos(admin, request.data, ["clave_admin", "telefono", "edad", "ocupacion"])
        if "rfc" in request.data:
            admin.rfc = mayusculas(request.data.get("rfc"))
        admin.update = timezone.now()
        admin.save()
        return Response({"message": "Administrador actualizado correctamente", "id": admin.id}, 200)

    # "Eliminar" un administrador = desactivar su usuario: PATCH /admin/?id=2
    # No se borra el registro; al quedar inactivo deja de aparecer en las listas y ya no puede iniciar sesión
    @transaction.atomic
    def patch(self, request, *args, **kwargs):
        if not es_administrador(request.user):
            return respuesta_sin_permiso()
        admin_id = id_de_peticion(request)
        if admin_id is None:
            return respuesta_sin_id()
        admin = get_object_or_404(Administradores, id=admin_id, user__is_active=True)
        if admin.user_id == request.user.id:
            return Response({"message": "No puedes desactivar tu propia cuenta"}, 400)
        admin.user.is_active = False
        admin.user.save()
        return Response({"message": "Administrador eliminado correctamente", "id": admin.id}, 200)

    # DELETE /admin/?id=2 hace lo mismo que PATCH: desactiva al administrador
    def delete(self, request, *args, **kwargs):
        return self.patch(request, *args, **kwargs)