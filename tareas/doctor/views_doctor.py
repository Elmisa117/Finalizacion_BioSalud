from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from datetime import datetime
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from datetime import timedelta
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.template.loader import render_to_string
from tareas.models import (
    Pacientes, 
    Fichaclinico, 
    Personal,
    Consultas,
    Hospitalizaciones,
    Consultaservicios, 
    Servicios,
    Habitaciones,
    Tiposhabitacion,
    Hospitalizacionservicios,
    Tiposalta,
    RecetasMedicas, 
    DetallesReceta
)

def validar_doctor(request):
    """Valida si el usuario está logueado y es de rol 'Doctor'"""
    return (request.session.get('usuario_id') and 
            request.session.get('rol') == 'Doctor')

from tareas.models import Fichaclinico

def menu_doctor(request):
    if not validar_doctor(request):
        return redirect('login')

    personal_id = request.session.get('usuario_id')
    nombre_completo = request.session.get('nombre', 'Doctor/a')

    ahora = timezone.now()
    hace_24_horas = ahora - timedelta(hours=24)

    consultas_recientes = Consultas.objects.filter(
        personalid=personal_id,
        fechaconsulta__gte=hace_24_horas
    ).count()

    pacientes_hospitalizados = Hospitalizaciones.objects.filter(
        personalid=personal_id,
        estado=True
    ).count()

    fichas = Fichaclinico.objects.filter(
        fechaapertura__gte=hace_24_horas,
        doctorid=personal_id
    ).select_related('pacienteid')

    return render(request, 'doctor/MenuDoctor.html', {
        'nombre_completo': nombre_completo,
        'total_consultas': consultas_recientes,
        'total_hospitalizados': pacientes_hospitalizados,
        'fichas': fichas,
    })


def ver_pacientes(request):
    if not validar_doctor(request):
        return redirect('login')

    try:
        search_query = request.GET.get('q', '').strip()
        search_by = request.GET.get('search-by', 'apellido')

        pacientes_list = Pacientes.objects.all()
        if search_query:
            if search_by == 'apellido':
                pacientes_list = pacientes_list.filter(apellidos__icontains=search_query)
            elif search_by == 'nombre':
                pacientes_list = pacientes_list.filter(nombres__icontains=search_query)
            elif search_by == 'cedula':
                pacientes_list = pacientes_list.filter(numerodocumento__icontains=search_query)
        pacientes_list = pacientes_list.order_by('-pacienteid')
        paginator = Paginator(pacientes_list, 10)
        page_number = request.GET.get('page')
        pacientes = paginator.get_page(page_number)

        return render(request, 'doctor/PacienteDoctor/PacienteDoctor.html', {
            'pacientes': pacientes,
            'total_pacientes': pacientes_list.count(),
            'search_query': search_query,
            'search_by': search_by,
        })

    except Exception as e:
        print(f"Error al obtener pacientes: {e}")
        return redirect('menu_doctor')
    

# Vista de perfil del doctor
def perfil_paciente_doctor(request, pacienteid):
    if not validar_doctor(request):
        return redirect('login')

    try:
        personal_id = request.session.get('usuario_id')
        paciente = get_object_or_404(Pacientes, pacienteid=pacienteid)

        hace_24h = timezone.now() - timedelta(hours=24)
        fichas_recientes = Fichaclinico.objects.filter(
            pacienteid=paciente,
            doctorid=personal_id,
            fechaapertura__gte=hace_24h
        ).order_by('-fechaapertura')

        # 🔧 Vincular consulta reciente a cada ficha (si existe)
        for ficha in fichas_recientes:
            ficha.consulta = Consultas.objects.filter(
                pacienteid=paciente,
                personalid=personal_id
            ).order_by('-fechaconsulta').first()

        return render(request, 'doctor/PacienteDoctor/PerfilPacienteDoctor.html', {
            'paciente': paciente,
            'fichas_recientes': fichas_recientes
        })

    except Exception as e:
        print(f"[Error] perfil_paciente_doctor: {e}")
        return redirect('ver_pacientes')

def perfil_doctor(request):
    """Muestra el perfil del doctor actual con estadísticas y últimas consultas"""
    if not validar_doctor(request):
        return redirect('login')

    try:
        personal_id = request.session.get('usuario_id')

        doctor = Personal.objects.get(
            personalid=personal_id,
            rol='Doctor'
        )

        total_pacientes = Consultas.objects.filter(
            personalid=personal_id
        ).values('pacienteid').distinct().count()

        total_consultas = Consultas.objects.filter(
            personalid=personal_id
        ).count()

        ultimas_consultas = Consultas.objects.filter(
            personalid=personal_id
        ).select_related('pacienteid').order_by('-fechaconsulta')[:5]

        return render(request, 'doctor/PerfilDoctor.html', {
            'doctor': doctor,
            'total_pacientes': total_pacientes,
            'total_consultas': total_consultas,
            'especialidad': doctor.especialidadid,
            'ultimas_consultas': ultimas_consultas
        })

    except Personal.DoesNotExist:
        return redirect('menu_doctor')

# Ver hospitalizaciones desde el módulo doctor
def ver_hospitalizaciones(request):
    """Muestra las hospitalizaciones activas del doctor"""
    if not validar_doctor(request):
        return redirect('login')

    try:
        personal_id = request.session.get('usuario_id')
        hospitalizaciones = Hospitalizaciones.objects.filter(
            personalid=personal_id,
            estado=True 
        ).select_related('pacienteid', 'habitacionid', 'habitacionid__tipohabitacionid')

        print("✅ Renderizando plantilla Hospitalizaciones.html")

        return render(request, 'doctor/Hospitalizaciones.html', {
            'hospitalizaciones': hospitalizaciones,
            'total_hospitalizados': hospitalizaciones.count()
        })

    except Exception as e:
        print(f"Error al obtener hospitalizaciones: {str(e)}")
        return redirect('menu_doctor')


#servicios de hospitalizacion

def servicios_hospitalizacion(request, hosp_id):
    try:
        hospitalizacion = Hospitalizaciones.objects.get(hospitalizacionid=hosp_id)
        personal_solicitante = hospitalizacion.personalid

        if request.method == 'POST':
            servicios_seleccionados = request.POST.getlist('servicios')

            for servicio_id in servicios_seleccionados:
                servicio = Servicios.objects.get(servicioid=servicio_id)
                cantidad_str = request.POST.get(f'cantidad_{servicio_id}', '').strip()
                try:
                    cantidad = int(cantidad_str)
                    if cantidad <= 0:
                        cantidad = 1  
                except (ValueError, TypeError):
                    cantidad = 1

                observaciones = request.POST.get(f'observacion_{servicio_id}', '').strip()
                Hospitalizacionservicios.objects.create(
                    hospitalizacionid=hospitalizacion,
                    servicioid=servicio,
                    cantidad=cantidad,
                    fechaservicio=timezone.now(),
                    observaciones=observaciones,
                    personalsolicitanteid=personal_solicitante,
                    fecharegistro=timezone.now(),
                    estado=True,
                    facturado=False
                )

            messages.success(request, "✅ Servicios registrados exitosamente.")
            return redirect('servicios_hospitalizacion', hosp_id=hosp_id)

        servicios_hospitalizacion = Hospitalizacionservicios.objects.filter(hospitalizacionid=hospitalizacion)

        return render(request, 'doctor/ServiciosHospitalizacion.html', {
            'hospitalizacion': hospitalizacion,
            'servicios_hospitalizacion': servicios_hospitalizacion,
            'personal_solicitante': personal_solicitante,
            'servicios_disponibles': Servicios.objects.all(),
        })

    except Hospitalizaciones.DoesNotExist:
        messages.error(request, "❌ Hospitalización no encontrada.")
        return redirect('ver_hospitalizaciones')
#
# alta doctor
#     
def alta_doctor(request, hosp_id):
    hospitalizacion = get_object_or_404(Hospitalizaciones, hospitalizacionid=hosp_id)
    
    if request.method == 'POST':
        tipoaltaid = request.POST.get('tipoaltaid')
        fechaalta = request.POST.get('fechaalta')
        diagnostico = request.POST.get('diagnostico', '')
        tratamientoaplicado = request.POST.get('tratamientoaplicado', '')
        observaciones = request.POST.get('observaciones', '')
        try:
            if fechaalta:
                fecha_dt = datetime.strptime(fechaalta, "%Y-%m-%d")
                fechaalta = timezone.make_aware(fecha_dt, timezone.get_current_timezone())
            else:
                fechaalta = timezone.now()
        except ValueError:
            fechaalta = timezone.now()
        if tipoaltaid:
            try:
                tipo_alta = Tiposalta.objects.get(tipoaltaid=tipoaltaid)
                hospitalizacion.tipoaltaid = tipo_alta
            except Tiposalta.DoesNotExist:
                hospitalizacion.tipoaltaid = None
                messages.error(request, '❌ El tipo de alta seleccionado no existe.')
        else:
            hospitalizacion.tipoaltaid = None
        hospitalizacion.fechaalta = fechaalta
        hospitalizacion.diagnostico = diagnostico
        hospitalizacion.tratamientoaplicado = tratamientoaplicado
        hospitalizacion.observaciones = observaciones
        try:
            hospitalizacion.estado = False 
            hospitalizacion.save()
            if hospitalizacion.habitacionid:
                Habitaciones.objects.filter(
                    habitacionid=hospitalizacion.habitacionid.habitacionid
                ).update(disponible=True)

            messages.success(request, '✅ Alta registrada exitosamente. La cama ha sido liberada.')
            return redirect('ver_hospitalizaciones')
        except Exception as e:
            messages.error(request, f'❌ Error al guardar el alta: {str(e)}')
            print(f"Error al guardar hospitalización: {str(e)}")
    tiposalta = Tiposalta.objects.filter(estado=True)
    
    return render(request, 'doctor/AltaDoctor.html', {
        'hospitalizacion': hospitalizacion,
        'tiposalta': tiposalta,
    })
def consulta_paciente(request, id):
    if not validar_doctor(request):
        return redirect('login')

    try:
        personal_id = request.session.get('usuario_id')
        paciente = get_object_or_404(Pacientes, pacienteid=id)

        if not Fichaclinico.objects.filter(
            pacienteid=id,
            doctorid=personal_id
        ).exists():
            return redirect('ver_pacientes')

        ficha_reciente = Fichaclinico.objects.filter(
            pacienteid=id,
            doctorid=personal_id
        ).order_by('-fechaapertura').first()

        servicios = Servicios.objects.all()
        tipos_habitacion = Tiposhabitacion.objects.all()
        habitaciones_disponibles = Habitaciones.objects.filter(estado=True, disponible=True)

        if request.method == 'POST':
            try:
                consulta = Consultas.objects.create(
                    pacienteid=paciente,
                    personalid_id=personal_id,
                    fechaconsulta=timezone.now(),
                    motivocita=request.POST.get('motivocita'),
                    diagnostico=request.POST.get('diagnostico'),
                    tratamiento=request.POST.get('tratamiento'),
                    observaciones=request.POST.get('observaciones'),
                    costo=request.POST.get('costo') or None,
                    fecharegistro=timezone.now(),
                    estado=request.POST.get('estado') == 'True',
                    facturado=False
                )
                messages.success(request, 'Consulta registrada exitosamente')
                return redirect('perfil_paciente_doctor', pacienteid=paciente.pacienteid)

            except Exception as e:
                messages.error(request, f'Error al guardar la consulta: {str(e)}')

        consultas = Consultas.objects.filter(
            pacienteid=id,
            personalid=personal_id
        ).order_by('-fechaconsulta')[:5]

        return render(request, 'doctor/nueva_consulta.html', {
            'paciente': paciente,
            'consultas_anteriores': consultas,
            'ficha_reciente': ficha_reciente,
            'servicios': servicios,
            'tipos_habitacion': tipos_habitacion,
            'habitaciones': habitaciones_disponibles
        })

    except Pacientes.DoesNotExist:
        return redirect('ver_pacientes')
def historial_paciente(request, pacienteid):
    if not validar_doctor(request):
        return redirect('login')

    personal_id = request.session.get('usuario_id')
    paciente = get_object_or_404(Pacientes, pacienteid=pacienteid)

    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')

    fichas = Fichaclinico.objects.filter(
        pacienteid=paciente,
        doctorid=personal_id
    )

    if fecha_inicio:
        try:
            fecha_inicio_obj = datetime.strptime(fecha_inicio, '%Y-%m-%d').date()
            fichas = fichas.filter(fechaapertura__date__gte=fecha_inicio_obj)
        except ValueError:
            fecha_inicio = None

    if fecha_fin:
        try:
            fecha_fin_obj = datetime.strptime(fecha_fin, '%Y-%m-%d').date()
            fichas = fichas.filter(fechaapertura__date__lte=fecha_fin_obj)
        except ValueError:
            fecha_fin = None

    context = {
        'paciente': paciente,
        'fichas': fichas.order_by('-fechaapertura'),
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
    }

    return render(request, 'doctor/PacienteDoctor/Historial_Doctor.html', context)
def logout_view(request):
    """Cierra la sesión del usuario"""
    request.session.flush()
    return redirect('login')

def ficha_clinico_doctor(request):
    """Gestiona la creación y visualización de fichas clínicas"""
    if not validar_doctor(request):
        return redirect('login')

    personal_id = request.session.get('usuario_id')

    if request.method == 'POST':
        try:
            paciente_id = request.POST.get('paciente_id')
            motivo = request.POST.get('motivo', '').strip()
            tipo = request.POST.get('tipo', '').strip()

            paciente = get_object_or_404(Pacientes, pacienteid=paciente_id)
            personal = get_object_or_404(Personal, personalid=personal_id)

            ficha = Fichaclinico.objects.create(
                pacienteid=paciente,
                personalid=personal,
                fechaapertura=timezone.now(),
                motivoconsulta=motivo,
                tipoatencion=tipo,
                estado="Activa",
            )

            fichas_24h = Fichaclinico.objects.filter(
                personalid=personal,
                fechaapertura__gte=timezone.now() - timedelta(hours=24)
            ).select_related('pacienteid')

            html = render_to_string('doctor/tabla_fichas.html', {'fichas': fichas_24h})
            return JsonResponse({'status': 'success', 'html': html})

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)})
    fichas_24h = Fichaclinico.objects.filter(
        personalid=personal_id,
        fechaapertura__gte=timezone.now() - timedelta(hours=24)
    ).select_related('pacienteid')

    return render(request, 'doctor/ficha_clinico_doctor.html', {
        'fichas': fichas_24h,
        'pacientes': Pacientes.objects.all() 
    })

def crear_consulta_doctor(request, pacienteid):
    if not validar_doctor(request):
        return redirect('login')

    paciente = get_object_or_404(Pacientes, pacienteid=pacienteid)
    personal_id = request.session.get('usuario_id')

    ficha_reciente = (
        Fichaclinico.objects
        .filter(
            pacienteid=paciente,
            doctorid=personal_id,
            fechaapertura__gte=timezone.now() - timedelta(hours=24),
            estado='Activa'
        )
        .order_by('-fechaapertura')
        .select_related('personalid')
        .first()
    )
    servicios = Servicios.objects.filter(estado=True)
    tipos_habitacion = Tiposhabitacion.objects.all()
    habitaciones_disponibles = Habitaciones.objects.filter(estado=True, disponible=True)

    if request.method == 'POST':
        motivocita = request.POST.get('motivocita', '').strip()
        diagnostico = request.POST.get('diagnostico', '').strip()
        tratamiento = request.POST.get('tratamiento', '').strip()
        observaciones = request.POST.get('observaciones', '').strip()
        estado = request.POST.get('estado', 'True') == 'True'
        costo = request.POST.get('costo')

        requiere_servicio = request.POST.get('requiere_servicio') == 'on'
        servicio_id = request.POST.get('servicioid')
        cantidad = request.POST.get('cantidad')
        observacion_servicio = request.POST.get('observaciones_servicio', '').strip()

        requiere_hospitalizacion = request.POST.get('requiere_hospitalizacion') == 'on'
        tipo_habitacion_id = request.POST.get('tipo_habitacion')
        habitacion_id = request.POST.get('habitacionid')
        motivo_hosp = request.POST.get('motivohospitalizacion', '').strip()

        if motivocita and diagnostico and tratamiento:
            consulta = Consultas.objects.create(
                pacienteid=paciente,
                personalid_id=personal_id,
                fechaconsulta=timezone.now(),
                motivocita=motivocita,
                diagnostico=diagnostico,
                tratamiento=tratamiento,
                observaciones=observaciones,
                estado=estado,
                costo=costo
            )
            if requiere_servicio and servicio_id and cantidad:
                Consultaservicios.objects.create(
                    consultaid=consulta,
                    servicioid_id=servicio_id,
                    cantidad=int(cantidad),
                    fechaservicio=timezone.now(),
                    observaciones=observacion_servicio,
                    fecharegistro=timezone.now(),
                    estado=True,
                    facturado=False
                )
            if requiere_hospitalizacion and habitacion_id and motivo_hosp:
                Hospitalizaciones.objects.create(
                    pacienteid=paciente,
                    personalid_id=personal_id,
                    habitacionid_id=habitacion_id,
                    fechaingreso=timezone.now(),
                    motivohospitalizacion=motivo_hosp,
                    fecharegistro=timezone.now(),
                    estado=True,
                    facturado=False
                )
                Habitaciones.objects.filter(pk=habitacion_id).update(disponible=False)
            if ficha_reciente:
                ficha_reciente.estado = "Atendida"
                ficha_reciente.save()
            messages.success(request, "✅ Consulta guardada exitosamente.")
            return redirect('ver_pacientes')
    return render(request, 'doctor/PacienteDoctor/ConsultaDoctor.html', {
        'paciente': paciente,
        'ficha_reciente': ficha_reciente,
        'servicios': servicios,
        'tipos_habitacion': tipos_habitacion,
        'habitaciones': habitaciones_disponibles,
    })
@require_GET
def habitaciones_disponibles(request, tipoid):
    habitaciones = Habitaciones.objects.filter(
        tipohabitacionid=tipoid,
        disponible=True,
        estado=True
    ).values('habitacionid', 'numero')

    data = {
        'habitaciones': [
            {
                'id': h['habitacionid'],
                'nombre': h['numero']
            } for h in habitaciones
        ]
    }
    return JsonResponse(data)
def actualizar_paciente_doctor(request, pacienteid):
    if not validar_doctor(request):
        return redirect('login')

    paciente = get_object_or_404(Pacientes, pacienteid=pacienteid)

    if request.method == 'POST':
        paciente.nombres = request.POST.get('nombres', paciente.nombres)
        paciente.apellidos = request.POST.get('apellidos', paciente.apellidos)
        paciente.numerodocumento = request.POST.get('numerodocumento', paciente.numerodocumento)
        paciente.telefono = request.POST.get('telefono', paciente.telefono)
        paciente.email = request.POST.get('email', paciente.email)
        paciente.direccion = request.POST.get('direccion', paciente.direccion)
        paciente.save()
        return redirect('perfil_paciente_doctor', pacienteid=pacienteid)

    return render(request, 'doctor/ActualizarPaciente.html', {'paciente': paciente})

def historial_paciente(request, pacienteid):
    paciente = get_object_or_404(Pacientes, pacienteid=pacienteid)
    fecha_inicio = request.GET.get('fecha_inicio')
    fecha_fin = request.GET.get('fecha_fin')
    fichas = Fichaclinico.objects.filter(pacienteid=paciente)
    if fecha_inicio:
        try:
            fecha_inicio_obj = datetime.strptime(fecha_inicio, '%Y-%m-%d').date()
            fichas = fichas.filter(fechaapertura__date__gte=fecha_inicio_obj)
        except ValueError:
            fecha_inicio = None  
    if fecha_fin:
        try:
            fecha_fin_obj = datetime.strptime(fecha_fin, '%Y-%m-%d').date()
            fichas = fichas.filter(fechaapertura__date__lte=fecha_fin_obj)
        except ValueError:
            fecha_fin = None 
    context = {
        'paciente': paciente,
        'fichas': fichas.order_by('-fechaapertura'),
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
    }
    return render(request, 'doctor/PacienteDoctor/Historial_Doctor.html', context)
def ver_historial_detalle_doctor(request, fichaid):
    if not validar_doctor(request):
        return redirect('login')

    personal_id = request.session.get('usuario_id')

    try:
        ficha = get_object_or_404(Fichaclinico, fichaid=fichaid)

        if ficha.doctorid_id != personal_id:
            return redirect('menu_doctor')

        enfermera_responsable = ficha.personalid if ficha.personalid.rol == 'Enfermería' else None
        doctor_responsable = ficha.doctorid if ficha.doctorid and ficha.doctorid.rol == 'Doctor' else None

        consultas = Consultas.objects.filter(
            pacienteid=ficha.pacienteid
        ).order_by('-fechaconsulta')

        hospitalizaciones = Hospitalizaciones.objects.filter(
            pacienteid=ficha.pacienteid
        ).order_by('-fechaingreso')

        return render(request, 'doctor/PacienteDoctor/Ver_Historial_Doctor.html', {
            'ficha': ficha,
            'doctor_responsable': doctor_responsable,
            'enfermera_responsable': enfermera_responsable,
            'consultas': consultas,
            'hospitalizaciones': hospitalizaciones
        })

    except Exception as e:
        print(f"[Error] ver_historial_detalle_doctor: {str(e)}")
        return redirect('menu_doctor')
def crear_receta_doctor(request, consultaid):
    # Verificar si el doctor está autenticado en la sesión
    doctor_id = request.session.get('usuario_id')
    if not doctor_id:
        messages.error(request, "Sesión expirada. Inicie sesión nuevamente.")
        return redirect('login')

    doctor = get_object_or_404(Personal, personalid=doctor_id)

    consulta = get_object_or_404(Consultas, consultaid=consultaid)
    paciente = consulta.pacienteid

    # Verificar si ya existe una receta para esta consulta
    receta_existente = RecetasMedicas.objects.filter(consultaid=consulta).first()
    detalles_receta = DetallesReceta.objects.filter(recetaid=receta_existente) if receta_existente else None

    if request.method == 'POST':
        # Solo crear una nueva receta si no existe ya una
        if receta_existente:
            messages.warning(request, "Ya existe una receta médica registrada para esta consulta.")
            return redirect('crear_receta_doctor', consultaid=consultaid)

        indicaciones = request.POST.get("indicaciones_generales", "").strip()

        receta = RecetasMedicas.objects.create(
            consultaid=consulta,
            personalid=doctor,
            indicaciones_generales=indicaciones,
            estado=True
        )

        medicamentos = request.POST.getlist('medicamento[]')
        dosis = request.POST.getlist('dosis[]')
        frecuencia = request.POST.getlist('frecuencia[]')
        duracion = request.POST.getlist('duracion[]')
        observaciones = request.POST.getlist('observaciones[]')

        for i in range(len(medicamentos)):
            nombre = medicamentos[i].strip()
            if nombre:
                DetallesReceta.objects.create(
                    recetaid=receta,
                    medicamento=nombre,
                    dosis=dosis[i].strip() if i < len(dosis) else '',
                    frecuencia=frecuencia[i].strip() if i < len(frecuencia) else '',
                    duracion=duracion[i].strip() if i < len(duracion) else '',
                    observaciones=observaciones[i].strip() if i < len(observaciones) else '',
                    estado=True
                )

        messages.success(request, "Receta creada correctamente.")
        return redirect('crear_receta_doctor', consultaid=consultaid)

    context = {
        "paciente": paciente,
        "consulta": consulta,
        "doctor": doctor,
        "fecha_actual": timezone.now(),
        "receta_existente": receta_existente,
        "detalles_receta": detalles_receta,
    }
    return render(request, 'doctor/PacienteDoctor/RecetaMedica.html', context)