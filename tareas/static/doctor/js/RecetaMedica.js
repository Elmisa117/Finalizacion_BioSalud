let contadorMedicamentos = 1;

// Agrega un nuevo bloque de medicamento al formulario
function agregarMedicamento() {
    contadorMedicamentos++;
    const container = document.getElementById('medicamentos-container');
    const nuevoMedicamento = document.createElement('div');
    nuevoMedicamento.className = 'medicamento-form';
    nuevoMedicamento.innerHTML = `
        <div class="medicamento-numero">Medicamento #${contadorMedicamentos}</div>
        <input type="text" name="medicamento[]" placeholder="Nombre del medicamento" required>
        <div class="medicamento-detalles-form">
            <input type="text" name="dosis[]" placeholder="Dosis (ej: 500mg, 1 comprimido)">
            <input type="text" name="frecuencia[]" placeholder="Frecuencia (ej: cada 8 horas)">
            <input type="text" name="duracion[]" placeholder="Duración (ej: 7 días)">
        </div>
        <textarea name="observaciones[]" rows="2" placeholder="Observaciones específicas para este medicamento"></textarea>
        <button type="button" class="btn-eliminar" onclick="eliminarMedicamento(this)">Eliminar</button>
    `;
    container.appendChild(nuevoMedicamento);
    actualizarNumeracion();
}

// Elimina un medicamento del formulario
function eliminarMedicamento(button) {
    const container = document.getElementById('medicamentos-container');
    if (container.children.length > 1) {
        button.parentElement.remove();
        actualizarNumeracion();
    } else {
        alert('Debe mantener al menos un medicamento en la receta');
    }
}

// Recalcula la numeración de medicamentos
function actualizarNumeracion() {
    const medicamentos = document.querySelectorAll('.medicamento-form');
    medicamentos.forEach((medicamento, index) => {
        const numero = medicamento.querySelector('.medicamento-numero');
        numero.textContent = `Medicamento #${index + 1}`;
    });
    contadorMedicamentos = medicamentos.length;
}

// Estilos para impresión
const estilosImpresion = `
    @media print {
        body * {
            visibility: hidden;
        }
        .receta-container, .receta-container * {
            visibility: visible;
        }
        .boton-volver, .botones-receta, .btn-volver {
            display: none !important;
        }
        .receta-container {
            position: absolute;
            left: 0;
            top: 0;
            width: 100%;
        }
    }
`;
const style = document.createElement('style');
style.textContent = estilosImpresion;
document.head.appendChild(style);

// Consola al enviar el formulario (solo para depuración)
document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("recetaForm");
    if (form) {
        form.addEventListener("submit", function (e) {
            console.log("✅ Formulario enviado con los siguientes medicamentos:");
            const medicamentos = document.querySelectorAll('input[name="medicamento[]"]');
            medicamentos.forEach((input, index) => {
                console.log(`- Medicamento #${index + 1}: ${input.value}`);
            });
        });
    }
});
