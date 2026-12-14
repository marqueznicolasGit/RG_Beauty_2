// Login.html: inicio de sesión de la propietaria y la asistente.
// La sesión viaja en una cookie HttpOnly: JavaScript no puede leerla ni guardarla.
const formulario = document.getElementById("formLogin");
const mensaje = document.getElementById("mensaje");
const boton = document.getElementById("btnEntrar");

// Si ya hay una sesión activa, ir directo al panel
api("/auth/yo").then(() => location.replace("/admin/panel")).catch(() => { });

formulario.addEventListener("submit", async evento => {
    evento.preventDefault();
    mensaje.textContent = "";
    boton.disabled = true;
    try {
        await api("/auth/login", "POST", {
            correo: document.getElementById("correo").value.trim(),
            password: document.getElementById("password").value
        });
        location.href = "/admin/panel";
    } catch (error) {
        mensaje.textContent = error.message;
    } finally {
        boton.disabled = false;
    }
});
