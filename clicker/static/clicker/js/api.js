// Capa de comunicación con el backend.
// Se encarga del CSRF y de hacer los POST a los endpoints JSON.

const csrfToken = document.querySelector(
    "#csrf-form input[name='csrfmiddlewaretoken']"
).value;


async function postRequest(url) {
    const response = await fetch(url, {
        method: "POST",
        headers: {
            "X-CSRFToken": csrfToken,
            "X-Requested-With": "XMLHttpRequest",
        },
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.message || "Ocurrió un error.");
    }

    return data;
}
