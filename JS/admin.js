// Panel administrativo. El servidor valida el rol en cada ruta; aquí solo se ocultan botones.
const $ = id => document.getElementById(id);
const dias = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];
let yo = null;

function avisar(texto, ok = false) {
    $("mensaje").textContent = texto;
    $("mensaje").classList.toggle("ok", ok);
}

// Llama a la API; si la sesión venció, vuelve al login
async function pedir(ruta, metodo, cuerpo) {
    try {
        return await api("/admin" + ruta, metodo, cuerpo);
    } catch (error) {
        if (error.status === 401) location.replace("/Login.html");
        throw error;
    }
}

// Ejecuta una acción y muestra el error si falla
async function intentar(accion, exito) {
    avisar("");
    try {
        await accion();
        if (exito) avisar(exito, true);
    } catch (error) {
        avisar(error.message);
    }
}

function tabla(titulos, filas, vacio) {
    if (!filas.length) return crear("p", {}, vacio);
    return crear("table", {},
        crear("thead", {}, crear("tr", {}, ...titulos.map(t => crear("th", {}, t)))),
        crear("tbody", {}, ...filas.map(celdas => crear("tr", {},
            ...celdas.map((c, i) => crear("td", { "data-t": titulos[i] }, c))))));
}

const boton = (texto, accion) => crear("button", { type: "button", onclick: accion }, texto);
const etiquetaEstado = estado => crear("span", { class: "estado " + estado }, estado);

function abrirDialogo(titulo, ...contenido) {
    $("dialogoTitulo").textContent = titulo;
    $("dialogoMensaje").textContent = "";
    $("dialogoCuerpo").replaceChildren(...contenido);
    $("dialogo").showModal();
}

function formularioDialogo(campos, textoBoton, alGuardar) {
    const formulario = crear("form", {}, ...campos, crear("button", { class: "principal" }, textoBoton));
    formulario.addEventListener("submit", async evento => {
        evento.preventDefault();
        $("dialogoMensaje").textContent = "";
        try {
            await alGuardar(formulario.elements);
            $("dialogo").close();
        } catch (error) {
            const campos = error.campos?.length ? ` (${error.campos.join(", ")})` : "";
            $("dialogoMensaje").textContent = error.message + campos;
        }
    });
    return formulario;
}

const campo = (texto, atributos) => crear("label", {}, texto, crear("input", atributos));

// ---------- Citas ----------
async function cargarCitas() {
    const f = $("filtroCitas").elements;
    const citas = await pedir(`/citas?desde=${f.desde.value}&hasta=${f.hasta.value}` +
        (f.estado.value ? `&estado=${f.estado.value}` : ""));
    $("tablaCitas").replaceChildren(tabla(["Fecha y hora", "Cliente", "Servicio", "Estado", "Acciones"],
        citas.map(c => {
            const abierta = c.estado === "Pendiente" || c.estado === "Confirmada";
            return [
                `${formatoFecha(c.fecha)} ${c.hora}–${c.hora_fin}`,
                `${c.nombre} ${c.apellido} · ${c.telefono}`,
                c.servicio,
                etiquetaEstado(c.estado),
                crear("div", { class: "acciones" },
                    boton("Ver", () => intentar(() => verCita(c.id_cita))),
                    c.estado === "Pendiente" && boton("Confirmar", () => cambiarEstado(c, "Confirmada")),
                    c.estado === "Confirmada" && boton("Atendida", () => cambiarEstado(c, "Atendida")),
                    c.estado === "Confirmada" && boton("Dejar pendiente", () => cambiarEstado(c, "Pendiente")),
                    abierta && boton("Reprogramar", () => reprogramar(c)),
                    abierta && boton("Cancelar cita", () => cancelar(c)))
            ];
        }), "No hay citas en estas fechas."));
}

function cambiarEstado(cita, estado) {
    intentar(async () => {
        await pedir(`/citas/${cita.id_cita}/estado`, "PATCH", { estado });
        await cargarCitas();
    }, `Cita N° ${cita.id_cita}: ${estado}.`);
}

function cancelar(cita) {
    abrirDialogo(`Cancelar la cita N° ${cita.id_cita}`,
        crear("p", {}, `${cita.nombre} ${cita.apellido}, ${formatoFecha(cita.fecha)} ${cita.hora}. El horario quedará libre.`),
        formularioDialogo([campo("Motivo (opcional)", { name: "motivo", maxlength: 200 })], "Sí, cancelar la cita",
            async e => {
                await pedir(`/citas/${cita.id_cita}/estado`, "PATCH", { estado: "Cancelada", motivo: e.motivo.value });
                await cargarCitas();
                avisar("Cita cancelada y horario liberado.", true);
            }));
}

function reprogramar(cita) {
    const horas = crear("select", { name: "hora", required: true });
    async function cargarHoras(fecha) {
        horas.replaceChildren();
        if (!fecha) return;
        try {
            const datos = await pedir(`/citas/${cita.id_cita}/disponibilidad?fecha=${fecha}`);
            horas.replaceChildren(...datos.horas.map(h => crear("option", {}, h)));
            $("dialogoMensaje").textContent = datos.mensaje;
        } catch (error) {
            $("dialogoMensaje").textContent = error.message;
        }
    }
    const fecha = crear("input", { type: "date", name: "fecha", required: true, min: fechaISO(new Date()), value: cita.fecha });
    fecha.addEventListener("change", () => cargarHoras(fecha.value));
    abrirDialogo(`Reprogramar la cita N° ${cita.id_cita}`, formularioDialogo([
        crear("label", {}, "Nueva fecha", fecha),
        crear("label", {}, "Nueva hora", horas),
        campo("Motivo (opcional)", { name: "motivo", maxlength: 200 })
    ], "Guardar cambio", async e => {
        await pedir(`/citas/${cita.id_cita}/reprogramar`, "PATCH",
            { fecha: e.fecha.value, hora_inicio: e.hora.value, motivo: e.motivo.value });
        await cargarCitas();
        avisar("Cita reprogramada.", true);
    }));
    cargarHoras(fecha.value);
}

async function verCita(id) {
    const c = await pedir(`/citas/${id}`);
    abrirDialogo(`Cita N° ${c.id_cita}`,
        crear("p", {}, `${c.nombre} ${c.apellido}`),
        crear("p", {}, `${c.telefono} · ${c.correo}`),
        crear("p", {}, `${c.servicio}: ${formatoFecha(c.fecha)} de ${c.hora} a ${c.hora_fin} (${c.estado})`),
        crear("h3", {}, "Historial de cambios"),
        c.historial.length ? crear("ul", {}, ...c.historial.map(h => {
            const d = h.detalle_cambio;
            const cambio = d.despues ? `${d.antes} → ${d.despues}` : `${d.estado_anterior || "nueva"} → ${d.estado_nuevo}`;
            return crear("li", {}, `${new Date(h.timestamp).toLocaleString("es-CL")} · ${h.realizado_por.nombre || h.realizado_por.rol}: ${cambio}${d.motivo ? " (" + d.motivo + ")" : ""}`);
        })) : crear("p", {}, "Sin registros."));
}

// ---------- Servicios ----------
async function cargarServicios() {
    const servicios = await pedir("/servicios");
    $("tablaServicios").replaceChildren(tabla(["Servicio", "Descripción", "Precio", "Duración", "Estado", "Acciones"],
        servicios.map(s => [s.nombre, s.descripcion || "—", formatoPrecio(s.precio), s.duracion_min + " min",
            s.activo ? "Activo" : "Desactivado",
            crear("div", { class: "acciones" },
                boton("Editar", () => editarServicio(s)),
                boton(s.activo ? "Desactivar" : "Activar", () => intentar(async () => {
                    const { id_servicio, ...datos } = s;
                    await pedir(`/servicios/${id_servicio}`, "PUT", { ...datos, activo: !s.activo });
                    await cargarServicios();
                })))]), "Aún no hay servicios."));
}

function editarServicio(s) {
    abrirDialogo(s ? "Editar servicio" : "Nuevo servicio", formularioDialogo([
        campo("Nombre", { name: "nombre", required: true, minlength: 2, maxlength: 100, value: s?.nombre }),
        crear("label", {}, "Descripción", crear("textarea", { name: "descripcion", maxlength: 500, rows: 3 }, s?.descripcion || "")),
        campo("Precio en pesos (0 = Consultar precio)", { name: "precio", type: "number", min: 0, required: true, value: s ? String(s.precio) : "0" }),
        campo("Duración en minutos", { name: "duracion", type: "number", min: 10, max: 480, required: true, value: s?.duracion_min ?? "60" })
    ], "Guardar", async e => {
        await pedir(s ? `/servicios/${s.id_servicio}` : "/servicios", s ? "PUT" : "POST", {
            nombre: e.nombre.value, descripcion: e.descripcion.value.trim(),
            precio: Number(e.precio.value), duracion_min: Number(e.duracion.value), activo: s ? s.activo : true
        });
        await cargarServicios();
        avisar("Servicio guardado.", true);
    }));
}

// ---------- Horarios y bloqueos ----------
async function cargarHorarios() {
    const semana = await pedir("/horarios");
    $("semana").replaceChildren(...semana.map(d => {
        const habil = crear("input", { type: "checkbox", checked: d.es_habil });
        const horas = [0, 1].flatMap(i => [d.rangos[i]?.inicio, d.rangos[i]?.fin])
            .map((valor, i) => crear("input", { type: "time", value: valor || "",
                "aria-label": `${dias[d.dia_semana]}: ${i % 2 ? "fin" : "inicio"} tramo ${i < 2 ? 1 : 2}` }));
        return crear("div", { class: "dia-horario" },
            crear("strong", {}, dias[d.dia_semana]),
            crear("label", {}, habil, "Hábil"),
            ...horas,
            boton("Guardar", () => intentar(async () => {
                const v = horas.map(h => h.value);
                let rangos = [[v[0], v[1]], [v[2], v[3]]].filter(([a, b]) => a || b).map(([inicio, fin]) => ({ inicio, fin }));
                if (!habil.checked && !rangos.length) rangos = [{ inicio: "09:00", fin: "18:00" }];
                if (!rangos.length || rangos.some(r => !r.inicio || !r.fin)) throw new Error("Completa la hora de inicio y de término.");
                await pedir(`/horarios/${d.dia_semana}`, "PUT", { es_habil: habil.checked, rangos });
            }, `Horario del ${dias[d.dia_semana].toLowerCase()} guardado.`)));
    }));

    const bloqueos = await pedir("/bloqueos");
    $("tablaBloqueos").replaceChildren(tabla(["Fecha", "Motivo", "Acciones"], bloqueos.map(b => [
        formatoFecha(b.fecha), b.motivo,
        boton("Quitar bloqueo", () => intentar(async () => {
            await pedir(`/bloqueos/${b.id_bloqueo}`, "DELETE");
            await cargarHorarios();
        }))]), "No hay días bloqueados."));
}

$("formBloqueo").addEventListener("submit", evento => {
    evento.preventDefault();
    const f = evento.target.elements;
    intentar(async () => {
        const { citas_afectadas } = await pedir("/bloqueos", "POST", { fecha: f.fecha.value, motivo: f.motivo.value });
        evento.target.reset();
        await cargarHorarios();
        avisar(citas_afectadas ? `Día bloqueado. Ojo: hay ${citas_afectadas} cita(s) ese día; revísalas en la agenda.` : "Día bloqueado.", !citas_afectadas);
    });
});

// ---------- Clientes ----------
async function cargarClientes() {
    const buscar = $("formClientes").elements.buscar.value.trim();
    const clientes = await pedir("/clientes?buscar=" + encodeURIComponent(buscar));
    $("tablaClientes").replaceChildren(tabla(["Nombre", "Teléfono", "Correo", "Historial"], clientes.map(c => [
        `${c.nombre} ${c.apellido}`, c.telefono, c.correo,
        boton("Ver atenciones", () => intentar(async () => {
            const citas = await pedir(`/clientes/${c.id_cliente}/historial`);
            abrirDialogo(`${c.nombre} ${c.apellido}`, crear("ul", {}, ...citas.map(x =>
                crear("li", {}, `${formatoFecha(x.fecha)} ${x.hora} · ${x.servicio} · ${x.estado}`))));
        }))]), "No se encontraron clientes."));
}

// ---------- Resumen ----------
async function cargarResumen() {
    const f = $("formResumen").elements;
    const r = await pedir(`/reportes?desde=${f.desde.value}&hasta=${f.hasta.value}`);
    $("cifras").replaceChildren(...[["Agendadas", r.agendadas], ["Atendidas", r.atendidas], ["Canceladas", r.canceladas]]
        .map(([t, n]) => crear("div", {}, crear("strong", {}, String(n)), t)));
}

// ---------- Asistente ----------
async function cargarAsistentes() {
    const lista = await pedir("/asistentes");
    $("tablaAsistentes").replaceChildren(tabla(["Nombre", "Correo", "Estado", "Acciones"], lista.map(a => [
        a.nombre, a.correo, a.activo ? "Activa" : "Desactivada",
        crear("div", { class: "acciones" },
            boton(a.activo ? "Desactivar" : "Activar", () => intentar(async () => {
                await pedir(`/asistentes/${a.id_usuario}`, "PATCH", { activo: !a.activo });
                await cargarAsistentes();
            })),
            boton("Cambiar contraseña", () => abrirDialogo(`Nueva contraseña para ${a.nombre}`, formularioDialogo([
                campo("Contraseña (mín. 8, letras y números)", { type: "password", name: "clave", minlength: 8, maxlength: 72, required: true, autocomplete: "new-password" })
            ], "Guardar", async e => {
                await pedir(`/asistentes/${a.id_usuario}`, "PATCH", { password: e.clave.value });
                avisar("Contraseña actualizada.", true);
            })))) ]), "No hay cuentas de asistente."));
}

$("formAsistente").addEventListener("submit", evento => {
    evento.preventDefault();
    const datos = Object.fromEntries(new FormData(evento.target));
    intentar(async () => {
        await pedir("/asistentes", "POST", datos);
        evento.target.reset();
        await cargarAsistentes();
    }, "Cuenta creada.");
});

// ---------- Navegación e inicio ----------
const vistas = { citas: cargarCitas, servicios: cargarServicios, horarios: cargarHorarios,
    clientes: cargarClientes, resumen: cargarResumen, asistente: cargarAsistentes };

function mostrar(nombre) {
    Object.keys(vistas).forEach(v => $("v-" + v).hidden = v !== nombre);
    document.querySelectorAll("nav [data-vista]").forEach(b => b.classList.toggle("activo", b.dataset.vista === nombre));
    intentar(vistas[nombre]);
}

for (const [id, cargar] of [["filtroCitas", cargarCitas], ["formClientes", cargarClientes], ["formResumen", cargarResumen]]) {
    $(id).addEventListener("submit", evento => { evento.preventDefault(); intentar(cargar); });
}
document.querySelectorAll("nav [data-vista]").forEach(b => b.addEventListener("click", () => mostrar(b.dataset.vista)));
$("nuevoServicio").addEventListener("click", () => editarServicio(null));
$("dialogoCerrar").addEventListener("click", () => $("dialogo").close());
$("salir").addEventListener("click", async () => {
    await api("/auth/logout", "POST").catch(() => { });
    location.replace("/Login.html");
});

(async function iniciar() {
    try {
        yo = await api("/auth/yo");
    } catch {
        return location.replace("/Login.html");
    }
    $("usuario").textContent = `${yo.nombre} · ${yo.rol}`;
    if (yo.rol !== "Propietaria") document.querySelectorAll("[data-propietaria]").forEach(e => e.remove());

    const hoy = new Date();
    for (const id of ["filtroCitas", "formResumen"]) {
        $(id).elements.desde.value = fechaISO(hoy);
        $(id).elements.hasta.value = fechaISO(hoy);
    }
    $("formResumen").elements.desde.value = fechaISO(new Date(hoy.getFullYear(), hoy.getMonth(), 1));
    $("panel").hidden = false;
    mostrar("citas");
})();
