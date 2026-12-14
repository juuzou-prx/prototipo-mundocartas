document.addEventListener('DOMContentLoaded', function () {
  var ventana = document.getElementById('modalConfirmar');
  if (!ventana) return;

  var formulario = document.getElementById('modalConfirmarForm');
  var titulo = document.getElementById('modalConfirmarTitulo');
  var mensaje = document.getElementById('modalConfirmarMensaje');
  var boton = document.getElementById('modalConfirmarBoton');

  ventana.addEventListener('show.bs.modal', function (evento) {
    var origen = evento.relatedTarget;
    formulario.action = origen.dataset.accion;
    titulo.textContent = origen.dataset.titulo;
    mensaje.textContent = origen.dataset.mensaje;
    boton.textContent = origen.dataset.boton || 'Confirmar';
    boton.className = 'btn ' + (origen.dataset.estilo || 'btn-primary');
  });
});