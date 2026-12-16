// Exclusão de item: confirma e envia o formulário (POST + CSRF) da página.
(function () {
    var form = document.getElementById("form-excluir-item");
    if (!form) return;

    document.querySelectorAll(".btn-excluir-item").forEach(function (botao) {
        botao.addEventListener("click", function () {
            var nome = botao.dataset.nome;
            var texto = 'Excluir o item "' + nome + '"?\n\n' +
                "O histórico de empréstimos dele também será apagado. " +
                "Essa ação não pode ser desfeita.";

            if (botao.dataset.ativo === "sim") {
                texto = 'O item "' + nome + '" está emprestado no momento e não ' +
                    "pode ser excluído antes da devolução.\n\nTentar mesmo assim?";
            }

            if (confirm(texto)) {
                form.action = botao.dataset.url;
                form.submit();
            }
        });
    });
})();
