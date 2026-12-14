// Funciones compartidas para hablar con el backend FastAPI
async function api(ruta, metodo = "GET", cuerpo) {
    let respuesta;
    try {
        respuesta = await fetch("/api/v1" + ruta, {
            method: metodo,
            headers: cuerpo ? { "Content-Type": "application/json" } : {},
            body: cuerpo ? JSON.stringify(cuerpo) : undefined,
            cache: "no-store"
        });
    } catch {
        throw new Error("No se pudo conectar con el servidor.");
    }
    const datos = await respuesta.json().catch(() => null);
    if (!respuesta.ok || datos === null) {
        const error = new Error(datos?.detail && typeof datos.detail === "string"
            ? datos.detail
            : "El servidor no respondió. Abre el sitio desde http://127.0.0.1:8000");
        error.status = respuesta.status;
        error.campos = datos?.campos || [];
        throw error;
    }
    return datos;
}

// Crea elementos usando textContent: el texto del usuario nunca se interpreta como HTML (evita XSS)
function crear(etiqueta, atributos = {}, ...hijos) {
    const elemento = document.createElement(etiqueta);
    for (const [clave, valor] of Object.entries(atributos)) {
        if (clave.startsWith("on")) elemento.addEventListener(clave.slice(2), valor);
        else if (valor !== false && valor !== null && valor !== undefined) elemento.setAttribute(clave, valor === true ? "" : valor);
    }
    elemento.append(...hijos.filter(h => h !== null && h !== undefined && h !== false));
    return elemento;
}

const formatoPrecio = precio => precio > 0 ? "$" + precio.toLocaleString("es-CL") : "Consultar precio";
const formatoFecha = iso => iso.split("-").reverse().join("/");
const fechaISO = f => `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}-${String(f.getDate()).padStart(2, "0")}`;
