// VARIABLES

        let fechaActual = new Date();
        fechaActual.setDate(1);

        let fechaSeleccionada = "";
        let horarioSeleccionado = "";

        // SELECCIONAR SERVICIO

        document.querySelectorAll('input[name="servicio"]')
            .forEach(input => {

                input.addEventListener("change", function () {

                    document.querySelectorAll(".servicio")
                        .forEach(s => s.classList.remove("seleccionado"));

                    this.closest(".servicio")
                        .classList.add("seleccionado");

                    document.getElementById("resServicio").textContent =
                        this.value;

                    document.getElementById("resDuracion").textContent =
                        this.dataset.duracion;

                });

            });

        // CALENDARIO

        const nombresMeses = [
            "Enero", "Febrero", "Marzo", "Abril",
            "Mayo", "Junio", "Julio", "Agosto",
            "Septiembre", "Octubre", "Noviembre", "Diciembre"
        ];

        const nombresDias = [
            "Lun", "Mar", "Mié", "Jue",
            "Vie", "Sáb", "Dom"
        ];

        function generarCalendario() {

            const calendario = document.getElementById("calendario");

            calendario.innerHTML = "";

            let anio = fechaActual.getFullYear();
            let mes = fechaActual.getMonth();

            document.getElementById("nombreMes").textContent =
                nombresMeses[mes] + " " + anio;

            nombresDias.forEach(dia => {

                let elemento = document.createElement("span");

                elemento.textContent = dia;
                elemento.className = "nombre-dia";

                calendario.appendChild(elemento);

            });

            let primerDia = new Date(anio, mes, 1).getDay();

            primerDia = (primerDia + 6) % 7;

            let cantidadDias = new Date(anio, mes + 1, 0).getDate();

            for (let i = 0; i < primerDia; i++) {

                let vacio = document.createElement("span");

                vacio.className = "dia vacio";

                calendario.appendChild(vacio);

            }

            for (let dia = 1; dia <= cantidadDias; dia++) {

                let elemento = document.createElement("span");

                elemento.className = "dia";
                elemento.textContent = dia;

                let fecha = new Date(anio, mes, dia);

                let hoy = new Date();
                hoy.setHours(0, 0, 0, 0);

                if (fecha < hoy || fecha.getDay() === 0) {

                    elemento.classList.add("deshabilitado");

                } else {

                    elemento.addEventListener("click", () => {

                        document.querySelectorAll(".dia")
                            .forEach(d => d.classList.remove("activo"));

                        elemento.classList.add("activo");

                        fechaSeleccionada =
                            `${dia}/${mes+1}/${anio}`;

                        document.getElementById("resFecha")
                            .textContent = fechaSeleccionada;

                        horarioSeleccionado = "";

                        document.getElementById("resHorario")
                            .textContent = "Por seleccionar";

                        generarHorarios();

                    });

                }

                calendario.appendChild(elemento);

            }

        }

        // CAMBIAR MES

        function cambiarMes(cantidad) {

            fechaActual.setMonth(fechaActual.getMonth() + cantidad);

            let hoy = new Date();
            hoy.setDate(1);

            if (fechaActual < hoy) {
                fechaActual = new Date(hoy);
            }

            fechaSeleccionada = "";
            horarioSeleccionado = "";

            document.getElementById("resFecha").textContent =
                "Por seleccionar";

            document.getElementById("resHorario").textContent =
                "Por seleccionar";

            generarCalendario();

            document.getElementById("horarios").innerHTML =
                '<p style="font-size:11px;color:#999">Selecciona una fecha.</p>';

        }

        // GENERAR HORARIOS

        function generarHorarios() {

            const horarios = document.getElementById("horarios");

            horarios.innerHTML = "";

            const horas = [
                "09:00", "10:00", "11:00",
                "12:00", "14:00", "15:00",
                "16:00", "17:00"
            ];

            horas.forEach(hora => {

                let boton = document.createElement("button");

                boton.className = "horario";
                boton.textContent = hora;

                boton.addEventListener("click", () => {

                    document.querySelectorAll(".horario")
                        .forEach(h => h.classList.remove("activo"));

                    boton.classList.add("activo");

                    horarioSeleccionado = hora;

                    document.getElementById("resHorario")
                        .textContent = hora;

                });

                horarios.appendChild(boton);

            });

        }

        // CONFIRMAR RESERVA

        function reservar() {

            let servicio = document.querySelector(
                'input[name="servicio"]:checked'
            );

            let nombre = document.getElementById("nombre").value.trim();

            let correo = document.getElementById("correo").value.trim();

            let telefono = document.getElementById("telefono").value.trim();

            if (!servicio) {
                alert("Selecciona un servicio.");
                return;
            }

            if (!fechaSeleccionada) {
                alert("Selecciona una fecha.");
                return;
            }

            if (!horarioSeleccionado) {
                alert("Selecciona un horario.");
                return;
            }

            if (!nombre || !correo || !telefono) {
                alert("Completa todos tus datos personales.");
                return;
            }

            if (!document.getElementById("correo").checkValidity()) {
                alert("Ingresa un correo electrónico válido.");
                return;
            }

            alert(
                "¡Solicitud de reserva completada!\n\n" +
                "Cliente: " + nombre + "\n" +
                "Servicio: " + servicio.value + "\n" +
                "Fecha: " + fechaSeleccionada + "\n" +
                "Horario: " + horarioSeleccionado
            );

        }

        // INICIAR CALENDARIO

        generarCalendario();