"""Login com limite de tentativas (proteção contra força bruta).

Após LIMITE falhas para o mesmo usuário ou para o mesmo IP, novas tentativas
ficam bloqueadas por BLOQUEIO_SEGUNDOS. A mensagem é a mesma exista ou não o
usuário, para não revelar quais contas existem.

Limitação: usa o cache padrão do Django (memória do processo). Em produção
com mais de um processo, configure um cache compartilhado (ex.: Redis ou
DatabaseCache) para o limite valer entre eles. Atrás de proxy, REMOTE_ADDR
precisa ser o IP real do cliente.
"""
from django.contrib.auth.views import LoginView
from django.core.cache import cache

LIMITE = 5
BLOQUEIO_SEGUNDOS = 15 * 60


def _chaves(request):
    usuario = (request.POST.get("username") or "").strip().lower()
    ip = request.META.get("REMOTE_ADDR", "")
    return [f"login-falhas:usuario:{usuario}", f"login-falhas:ip:{ip}"]


class LoginComLimite(LoginView):
    def post(self, request, *args, **kwargs):
        if any(cache.get(chave, 0) >= LIMITE for chave in _chaves(request)):
            contexto = self.get_context_data(form=self.get_form_class()(request), bloqueado=True)
            return self.render_to_response(contexto, status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        for chave in _chaves(self.request):
            cache.add(chave, 0, BLOQUEIO_SEGUNDOS)
            try:
                cache.incr(chave)
            except ValueError:  # expirou entre o add e o incr
                cache.set(chave, 1, BLOQUEIO_SEGUNDOS)
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(_chaves(self.request)[0])
        return super().form_valid(form)
