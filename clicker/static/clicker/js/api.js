// Capa de comunicación con el backend.
// Se encarga del CSRF y de hacer los POST a los endpoints JSON.

const csrfToken = document.querySelector(
    "#csrf-form input[name='csrfmiddlewaretoken']"
).value;


async function postRequest(url, data = null) {
    const options = {
        method: "POST",
        headers: {
            "X-CSRFToken": csrfToken,
            "X-Requested-With": "XMLHttpRequest",
        },
    };

    // `data` opcional: se manda como form-urlencoded para que Django lo lea
    // en `request.POST`. Sin `data`, el POST va sin cuerpo (caso del clicker).
    if (data) {
        options.body = new URLSearchParams(data);
        options.headers["Content-Type"] =
            "application/x-www-form-urlencoded";
    }

    const response = await fetch(url, options);

    const data_ = await response.json();

    if (!response.ok) {
        throw new Error(data_.message || "Ocurrió un error.");
    }

    return data_;
}
