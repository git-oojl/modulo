# Datos demo

La semilla existe para que un clon local sea demostrable y para que pruebas
manuales puedan atravesar estados y relaciones realistas. Los contactos y las
operaciones son sintéticos; algunas propiedades incluyen fotografías del archivo
proporcionado para el proyecto. No sustituye respaldo, anonimización ni migración.

## Contrato de la semilla

El comando se ubica en core/management/commands/seed_demo.py y es idempotente:
reconoce el conjunto demo, lo crea si falta y actualiza sus registros
conocidos. No debe borrar ni modificar registros ajenos al conjunto sintético.

Los datos están centrados en Tijuana, Mexicali y la costa de Baja California.
Incluyen una organización, fuentes, administración, gerencia, asesores,
contactos en distintos estados, historial CRM, inmuebles con todo el ciclo de
inventario, citas con resultados variados, intereses, seguimientos y cierres
vigente/anulado. Así se puede comprobar listas, filtros, permisos, reglas de
publicación y estados excepcionales sin inventar fixtures en componentes.

## Requisitos y ejecución

Primero debe existir el entorno backend, backend/.env y una base PostgreSQL con
migraciones:

~~~powershell
docker compose -f infra/compose.yaml up -d --wait
cd backend
uv sync --frozen
uv run --frozen --env-file .env python manage.py migrate
uv run --frozen --env-file .env python manage.py seed_demo
~~~

En Windows, la opción [6] del preparador crea backend/.env si falta, sincroniza
el backend, inicia PostgreSQL, verifica que la configuración efectiva apunte a
la base local de Compose, aplica migraciones y ejecuta la semilla. Requiere uv
y Docker con Compose; no prepara el frontend. No borra el volumen ni decide por
ti si los datos de una base deben conservarse.

## Cuentas y seguridad

Las credenciales se documentan en backend/README.md exclusivamente para esta
base sintética local. Todas usan la misma contraseña intencionalmente porque
permiten recorrer roles durante desarrollo. Jamás copies esas cuentas a una
instalación pública, no las reutilices fuera de local y no transformes esta
tabla en un mecanismo de onboarding.

## Uso responsable

- Ejecuta seed_demo en una base local destinada a desarrollo o demostración.
- No la ejecutes contra producción, staging con datos de personas o una base
  compartida sin confirmar que acepta este conjunto de prueba.
- No edites la base demo directamente para “arreglar” la semilla; corrige el
  comando para que un entorno nuevo reproduzca el comportamiento.
- Si añades una entidad o un estado que requiere demostración, amplía la
  semilla de forma idempotente y añade una prueba adecuada.
- Si cambia un usuario, propiedad o estado nombrado en documentación, actualiza
  esta guía y backend/README.md en el mismo cambio.

`seed_demo` crea un entorno sintético para desarrollo local. No contiene clientes reales y no sustituye una política de respaldo.

La semilla incluye organización de Baja California, administración, gerencia y
cuatro agentes; propiedades con y sin fotografías, contactos, citas, seguimientos,
intereses, cierres y comisiones de diferentes estados y periodos. Las fotos
incluidas en el repositorio se copian a `backend/media/`. Las cuentas nuevas usan
`DemoPassword123!`; las existentes conservan su contraseña. Consulta
[backend/README.md](../backend/README.md) para los usuarios.

Si la opción [6] rechaza el destino, comprueba `backend/.env` y las variables
de entorno de la terminal: estas pueden tener precedencia. La opción requiere
DEBUG activo, host local y la base, usuario y puerto del Compose del proyecto.
Si falla la conexión, comprueba Docker, el puerto y las credenciales de un
volumen existente; cambiar variables de Compose no cambia automáticamente la
contraseña de un PostgreSQL ya inicializado. No borres el volumen para resolverlo
sin haber decidido qué hacer con los datos y respaldos.
