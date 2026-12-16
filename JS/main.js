// reservas.html: catálogo, disponibilidad y reserva conectados a la base de datos

const $ = id => document.getElementById(id);
const nombresMeses = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];
const nombresDias = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];

let fechaActual = new Date();
fechaActual.setDate(1);

let servicio = null;
let fechaSeleccionada = "";      // formato AAAA-MM-DD
let horarioSeleccionado = "";
let consultaActual = 0;          // descarta respuestas atrasadas

function mostrarResumen() {
    $("resServicio").textContent = servicio ? servicio.nombre : "Por seleccionar";
    $("resDuracion").textContent = servicio ? servicio.duracion_min + " min" : "Según servicio";
    $("resPrecio").textContent = servicio ? formatoPrecio(servicio.precio) : "Según servicio";
    $("resFecha").textContent = fechaSeleccionada ? formatoFecha(fechaSeleccionada) : "Por seleccionar";
    $("resHorario").textContent = horarioSeleccionado || "Por seleccionar";
}

function avisoHorarios(texto) {
    $("horarios").replaceChildren(crear("p", { class: "aviso" }, texto));
}

// 1. SERVICIOS
async function cargarServicios() {
    try {
        const servicios = await api("/servicios");
        $("servicios").replaceChildren(...servicios.map(s => crear("label", { class: "servicio" },
            crear("input", { type: "radio", name: "servicio", value: s.id_servicio, onchange: evento => elegirServicio(s, evento.target) }),
            crear("div", { class: "imagen-servicio" }, "RG"),
            crear("div", {},
                crear("h3", {}, s.nombre),
                s.descripcion ? crear("p", {}, s.descripcion) : null,
                crear("p", {}, `Duración referencial: ${s.duracion_min} min`),
                crear("span", {}, formatoPrecio(s.precio))))));
        if (!servicios.length) $("servicios").replaceChildren(crear("p", { class: "aviso" }, "No hay servicios disponibles."));
    } catch (error) {
        $("servicios").replaceChildren(crear("p", { class: "mensaje" }, error.message));
    }
}

function elegirServicio(nuevo, input) {
    document.querySelectorAll(".servicio").forEach(s => s.classList.remove("seleccionado"));
    input.closest(".servicio").classList.add("seleccionado");
    servicio = nuevo;
    horarioSeleccionado = "";
    mostrarResumen();
    cargarHorarios();
}

// 2. CALENDARIO
async function generarCalendario() {
    const calendario = $("calendario");
    const anio = fechaActual.getFullYear();
    const mes = fechaActual.getMonth();
    $("nombreMes").textContent = nombresMeses[mes] + " " + anio;

    let inhabiles = new Set();
    try {
        inhabiles = new Set((await api(`/calendario?anio=${anio}&mes=${mes + 1}`)).inhabiles);
    } catch (error) {
        avisoHorarios(error.message);
    }
    if (mes !== fechaActual.getMonth() || anio !== fechaActual.getFullYear()) return;

    const hoy = new Date();
    hoy.setHours(0, 0, 0, 0);
    const primerDia = (new Date(anio, mes, 1).getDay() + 6) % 7;
    const celdas = nombresDias.map(d => crear("span", { class: "nombre-dia" }, d));
    for (let i = 0; i < primerDia; i++) celdas.push(crear("span", { class: "dia vacio" }));

    for (let dia = 1; dia <= new Date(anio, mes + 1, 0).getDate(); dia++) {
        const fecha = new Date(anio, mes, dia);
        const iso = fechaISO(fecha);
        const elemento = crear("span", { class: "dia", "data-fecha": iso }, String(dia));
        if (fecha < hoy || inhabiles.has(iso)) {
            elemento.classList.add("deshabilitado");
        } else {
            if (iso === fechaSeleccionada) elemento.classList.add("activo");
            elemento.addEventListener("click", () => {
                document.querySelectorAll(".dia").forEach(d => d.classList.remove("activo"));
                elemento.classList.add("activo");
                fechaSeleccionada = iso;
                horarioSeleccionado = "";
                mostrarResumen();
                cargarHorarios();
            });
        }
        celdas.push(elemento);
    }
    calendario.replaceChildren(...celdas);
}

function cambiarMes(cantidad) {
    fechaActual.setMonth(fechaActual.getMonth() + cantidad);
    const hoy = new Date();
    hoy.setDate(1);
    if (fechaActual < hoy) fechaActual = new Date(hoy);
    generarCalendario();
}

async function cargarHorarios() {
    const consulta = ++consultaActual;
    if (!fechaSeleccionada) return avisoHorarios("Primero selecciona una fecha.");
    if (!servicio) return avisoHorarios("Selecciona un servicio para ver las horas libres.");
    avisoHorarios("Buscando horas libres...");
    try {
        const datos = await api(`/disponibilidad?id_servicio=${servicio.id_servicio}&fecha=${fechaSeleccionada}`);
        if (consulta !== consultaActual) return;
        if (!datos.horas.length) return avisoHorarios(datos.mensaje);
        $("horarios").replaceChildren(...datos.horas.map(hora => crear("button", {
            type: "button",
            class: "horario" + (hora === horarioSeleccionado ? " activo" : ""),
            onclick: evento => {
                document.querySelectorAll(".horario").forEach(h => h.classList.remove("activo"));
                evento.target.classList.add("activo");
                horarioSeleccionado = hora;
                mostrarResumen();
            }
        }, hora)));
    } catch (error) {
        if (consulta === consultaActual) avisoHorarios(error.message);
    }
}

// 3. CONFIRMAR RESERVA
function normalizarTelefono(texto) {
    const numero = texto.replace(/[\s\-()]/g, "");
    if (/^9\d{8}$/.test(numero)) return "+56" + numero;
    if (/^569\d{8}$/.test(numero)) return "+" + numero;
    return numero;
}

function marcarErrores(campos) {
    ["nombre", "apellido", "correo", "telefono"].forEach(id => $(id).classList.toggle("error", campos.includes(id)));
    document.querySelector(".consentimiento").classList.toggle("error", campos.includes("consentimiento"));
}

async function reservar(evento) {
    evento.preventDefault();
    const mensaje = $("mensaje");
    mensaje.textContent = "";

    const datos = {
        nombre: $("nombre").value.trim(),
        apellido: $("apellido").value.trim(),
        correo: $("correo").value.trim(),
        telefono: normalizarTelefono($("telefono").value)
    };

    const invalidos = [];
    if (datos.nombre.length < 2) invalidos.push("nombre");
    if (datos.apellido.length < 2) invalidos.push("apellido");
    if (!datos.correo || !$("correo").checkValidity()) invalidos.push("correo");
    if (!/^\+569\d{8}$/.test(datos.telefono)) invalidos.push("telefono");
    if (!$("consentimiento").checked) invalidos.push("consentimiento");
    marcarErrores(invalidos);

    if (!servicio) return mensaje.textContent = "Selecciona un servicio.";
    if (!fechaSeleccionada) return mensaje.textContent = "Selecciona una fecha.";
    if (!horarioSeleccionado) return mensaje.textContent = "Selecciona un horario.";
    if (invalidos.length) return mensaje.textContent = "Completa o corrige los campos marcados.";

    $("btnReservar").disabled = true;
    try {
        const cita = await api("/reservas", "POST", {
            ...datos, consentimiento: true, id_servicio: servicio.id_servicio,
            fecha: fechaSeleccionada, hora_inicio: horarioSeleccionado
        });
        mostrarComprobante(cita);
    } catch (error) {
        mensaje.textContent = error.message;
        marcarErrores(error.campos || []);
        if (error.status === 409) {
            horarioSeleccionado = "";
            mostrarResumen();
            cargarHorarios();
        }
    } finally {
        $("btnReservar").disabled = false;
    }
}

function mostrarComprobante(cita) {
    const filas = [
        ["Reserva N°", cita.id_cita], ["Cliente", `${cita.nombre} ${cita.apellido}`],
        ["Servicio", cita.servicio], ["Fecha", formatoFecha(cita.fecha)],
        ["Horario", `${cita.hora} a ${cita.hora_fin}`], ["Precio", formatoPrecio(cita.precio)],
        ["Estado", cita.estado]
    ];
    $("datosComprobante").replaceChildren(...filas.flatMap(([t, v]) => [crear("dt", {}, t), crear("dd", {}, String(v))]));
    document.querySelectorAll("main > .seccion").forEach(s => s.hidden = s.id !== "comprobante");
    $("comprobante").focus();
}

$("formReserva").addEventListener("submit", reservar);
// Quita la marca roja apenas la persona corrige el campo
$("formReserva").addEventListener("input", e => (e.target.closest(".consentimiento") || e.target).classList.remove("error"));
cargarServicios();
generarCalendario();