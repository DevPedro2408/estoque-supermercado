from django.db.models import ProtectedError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import exception_handler


def tratar_excecao(exc, context):
    """Tratador de erros da API (configurado em REST_FRAMEWORK no settings.py).

    Faz duas coisas: mensagem do 404 em português e erro 409 para PROTECT.

    Quando alguém tenta apagar um registro que ainda está em uso por outro
    (relação on_delete=PROTECT), o Django levanta ProtectedError. Sem este
    tratamento a resposta seria um 500. Aqui ela vira um 409 (Conflict)
    com uma mensagem clara.
    """
    if isinstance(exc, ProtectedError):
        em_uso = list(exc.protected_objects)
        total = len(em_uso)
        meta = em_uso[0]._meta
        nome = meta.verbose_name if total == 1 else meta.verbose_name_plural
        return Response(
            {
                "detail": (
                    f"Não é possível excluir: este registro está em uso por "
                    f"{total} {nome}. Remova ou altere esses registros antes."
                )
            },
            status=status.HTTP_409_CONFLICT,
        )

    # id inexistente: o Django devolve a mensagem em inglês
    # ("No Item matches the given query."). Aqui ela vira português.
    if isinstance(exc, (Http404, NotFound)):
        return Response(
            {"detail": "Não encontrado."}, status=status.HTTP_404_NOT_FOUND
        )

    # qualquer outro erro: comportamento padrão do DRF (400, 405...)
    return exception_handler(exc, context)
