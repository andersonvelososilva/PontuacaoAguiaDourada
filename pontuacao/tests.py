from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from .models import Unidade, Desbravador, Pontuacao, ConfiguracaoSistema

class PontuacaoCompletaTest(TestCase):
    def setUp(self):
        # 1. Unidades
        self.unidade_a = Unidade.objects.create(nome="Águias", ativo=True)
        self.unidade_b = Unidade.objects.create(nome="Falcões", ativo=True)

        # 2. Usuários
        self.diretoria_user = User.objects.create_superuser(
            username="diretor",
            email="diretor@clube.com",
            password="diretorpassword123"
        )
        self.user_joao = User.objects.create_user(
            username="joao",
            password="senha123"
        )
        self.user_beatriz = User.objects.create_user(
            username="beatriz",
            password="senha123"
        )
        self.user_inativo = User.objects.create_user(
            username="carlos",
            password="senha123",
            is_active=False
        )

        # 3. Desbravadores
        self.desbravador_joao = Desbravador.objects.create(
            nome="João Silva",
            unidade=self.unidade_a,
            user=self.user_joao,
            ativo=True
        )
        self.desbravador_beatriz = Desbravador.objects.create(
            nome="Beatriz Santos",
            unidade=self.unidade_b,
            user=self.user_beatriz,
            ativo=True
        )
        self.desbravador_carlos = Desbravador.objects.create(
            nome="Carlos Souza",
            unidade=self.unidade_a,
            user=self.user_inativo,
            ativo=False
        )

        # 4. Lançamentos Iniciais
        Pontuacao.objects.create(desbravador=self.desbravador_joao, pontos=50, motivo="Presença", criado_por=self.diretoria_user)
        Pontuacao.objects.create(desbravador=self.desbravador_beatriz, pontos=100, motivo="Campeã Ordem Unida", criado_por=self.diretoria_user)

        # 5. Configuração Inicial
        self.config = ConfiguracaoSistema.get_solo()
        self.config.ranking_modo = 'COMPLETO'
        self.config.mostrar_nomes_ranking = True
        self.config.mostrar_pontos_ranking = True
        self.config.save()

    # --- 1. TESTES DA TELA INICIAL LIMPA (HOME /) ---

    def test_pagina_inicial_exibe_titulo_e_opcoes_ver_ranking_e_entrar(self):
        response = self.client.get(reverse('pontuacao:index'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sistema de Pontos")
        self.assertContains(response, "Ver Ranking")
        self.assertContains(response, "Entrar")

    # --- 2. TESTES DE LOGIN E REDIRECIONAMENTO ---

    def test_login_diretoria_redireciona_para_painel_diretoria(self):
        client = Client()
        response = client.post(reverse('pontuacao:login'), {'username': 'diretor', 'password': 'diretorpassword123'})
        self.assertRedirects(response, '/diretoria/')

    def test_login_desbravador_redireciona_para_perfil(self):
        client = Client()
        response = client.post(reverse('pontuacao:login'), {'username': 'joao', 'password': 'senha123'})
        self.assertRedirects(response, '/perfil/')

    def test_login_credenciais_invalidas(self):
        client = Client()
        response = client.post(reverse('pontuacao:login'), {'username': 'joao', 'password': 'senhaincorreta'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Usuário ou senha incorretos")

    # --- 3. TESTES DE AUTORIZAÇÃO E SEGURANÇA ---

    def test_desbravador_bloqueado_ao_acessar_painel_diretoria(self):
        client = Client()
        client.login(username='joao', password='senha123')
        response = client.get(reverse('pontuacao:diretoria_dashboard'))
        self.assertEqual(response.status_code, 403)

    def test_desbravador_bloqueado_ao_acessar_perfil_de_outro_membro(self):
        client = Client()
        client.login(username='joao', password='senha123')
        response = client.get(f"{reverse('pontuacao:perfil')}?id={self.desbravador_beatriz.id}")
        self.assertEqual(response.status_code, 403)

    def test_diretoria_acessa_painel_com_sucesso(self):
        client = Client()
        client.login(username='diretor', password='diretorpassword123')
        response = client.get(reverse('pontuacao:diretoria_dashboard'))
        self.assertEqual(response.status_code, 200)

    # --- 4. TESTES DE LANÇAMENTO E REMOÇÃO DE PONTOS ---

    def test_lancar_pontos_positivos(self):
        client = Client()
        client.login(username='diretor', password='diretorpassword123')

        response = client.post(reverse('pontuacao:diretoria_pontuacao'), {
            'desbravador': self.desbravador_joao.id,
            'tipo': 'ADICIONAR',
            'quantidade': 20,
            'motivo': 'Especialidade de Acampamento'
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.desbravador_joao.total_pontos, 70)

    def test_lancar_remocao_de_pontos_punicao(self):
        client = Client()
        client.login(username='diretor', password='diretorpassword123')

        response = client.post(reverse('pontuacao:diretoria_pontuacao'), {
            'desbravador': self.desbravador_joao.id,
            'tipo': 'REMOVER',
            'quantidade': 15,
            'motivo': 'Atraso na Formação'
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.desbravador_joao.total_pontos, 35)

    # --- 5. TESTES DE CLASSIFICAÇÃO INDIVIDUAL NO PERFIL ---

    def test_desbravador_ve_propria_posicao_no_perfil_mesmo_ranking_oculto(self):
        self.config.ranking_modo = 'OCULTO'
        self.config.save()

        client = Client()
        client.login(username='joao', password='senha123')
        response = client.get(reverse('pontuacao:perfil'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['posicao_ranking'], 2)

    # --- 6. TESTES DA ROTA DEDICADA DE RANKING PÚBLICO (/ranking/) E ATUALIZAÇÃO DINÂMICA ---

    def test_ranking_modo_completo_no_endpoint_ranking(self):
        self.config.ranking_modo = 'COMPLETO'
        self.config.save()

        response = self.client.get(reverse('pontuacao:public_ranking'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Beatriz Santos")
        self.assertContains(response, "João Silva")

    def test_ranking_modo_parcial_no_endpoint_ranking(self):
        self.config.ranking_modo = 'PARCIAL'
        self.config.ranking_limite_publico = 1
        self.config.save()

        response = self.client.get(reverse('pontuacao:public_ranking'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['ranking_list']), 1)
        self.assertContains(response, "Beatriz Santos")
        self.assertNotContains(response, "João Silva")

    def test_ranking_modo_oculto_no_endpoint_ranking(self):
        self.config.ranking_modo = 'OCULTO'
        self.config.save()

        response = self.client.get(reverse('pontuacao:public_ranking'))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context['ranking_list'])
        self.assertContains(response, "Ranking Indisponível no Momento")

    def test_atualizacao_dinamica_apos_modificacao_na_diretoria(self):
        client = Client()
        client.login(username='diretor', password='diretorpassword123')

        # Diretoria altera o ranking para OCULTO via formulário de configurações
        response_post = client.post(reverse('pontuacao:diretoria_configuracoes'), {
            'ranking_modo': 'OCULTO',
            'ranking_limite_publico': 3,
            'mostrar_nomes_ranking': True,
            'mostrar_pontos_ranking': True,
            'mostrar_fotos_ranking': False,
        })
        self.assertEqual(response_post.status_code, 302)

        # Consulta pública a /ranking/ deve refletir imediatamente a alteração para OCULTO
        response_public = self.client.get(reverse('pontuacao:public_ranking'))
        self.assertEqual(response_public.status_code, 200)
        self.assertIsNone(response_public.context['ranking_list'])
        self.assertContains(response_public, "Ranking Indisponível no Momento")

    def test_lancamento_em_massa_por_unidade_e_checkboxes(self):
        client = Client()
        client.login(username='diretor', password='diretorpassword123')

        # Lançamento em massa para toda a unidade Águias
        response = client.post(reverse('pontuacao:diretoria_pontuacao'), {
            'modo': 'MASSA',
            'unidade_id': str(self.unidade_a.id),
            'tipo': 'ADICIONAR',
            'quantidade': 15,
            'motivo': 'Presença na Reunião',
        })
        self.assertEqual(response.status_code, 302)

        # João Silva (unidade Águias) tinha 50 e deve ter ficado com 65 pontos (50 + 15)
        self.assertEqual(self.desbravador_joao.total_pontos, 65)
        # Beatriz (unidade Falcões) não foi afetada e continua com seus 100 pontos iniciais
        self.assertEqual(self.desbravador_beatriz.total_pontos, 100)

    def test_punicao_rapida_padrao_e_customizada(self):
        client = Client()
        client.login(username='diretor', password='diretorpassword123')

        # 1. Punição rápida padrão (-1 ponto)
        res1 = client.post(reverse('pontuacao:diretoria_punicao_rapida'), {
            'desbravador_id': str(self.desbravador_joao.id),
            'motivo_opcao': 'Desobediência',
            'quantidade': '1',
        })
        self.assertEqual(res1.status_code, 302)
        p1 = Pontuacao.objects.filter(desbravador=self.desbravador_joao).order_by('-id').first()
        self.assertEqual(p1.pontos, -1)
        self.assertEqual(p1.motivo, 'Punição: (Desobediência)')
        self.assertEqual(self.desbravador_joao.total_pontos, 49)

        # 2. Punição rápida customizada (-3 pontos)
        res2 = client.post(reverse('pontuacao:diretoria_punicao_rapida'), {
            'desbravador_id': str(self.desbravador_beatriz.id),
            'motivo_opcao': 'Palavrão',
            'quantidade': '3',
        })
        self.assertEqual(res2.status_code, 302)
        p2 = Pontuacao.objects.filter(desbravador=self.desbravador_beatriz).order_by('-id').first()
        self.assertEqual(p2.pontos, -3)
        self.assertEqual(p2.motivo, 'Punição: (Palavrão)')
        self.assertEqual(self.desbravador_beatriz.total_pontos, 97)

    def test_admin_cancelar_acoes_diretor_e_restricao(self):
        admin_user = User.objects.create_superuser(username='admin', password='adminpassword123')
        outro_diretor = User.objects.create_superuser(username='gabriel', password='bibi05')

        # Lançamentos de dois diretores diferentes
        Pontuacao.objects.create(desbravador=self.desbravador_joao, pontos=20, motivo="Atividade", criado_por=outro_diretor)
        Pontuacao.objects.create(desbravador=self.desbravador_joao, pontos=-5, motivo="Punição: (Outro)", criado_por=outro_diretor)
        # João tinha 50 (diretor), agora +20 -5 = 65

        # Diretor não-admin não pode cancelar ações de outro diretor
        client_dir = Client()
        client_dir.login(username='diretor', password='diretorpassword123')
        res_forbidden = client_dir.post(reverse('pontuacao:diretoria_cancelar_acoes_diretor'), {
            'diretor_id': str(outro_diretor.id),
        })
        self.assertEqual(res_forbidden.status_code, 403)
        self.assertEqual(self.desbravador_joao.total_pontos, 65)

        # Usuário 'admin' cancela todas as ações de 'gabriel' (positivas e negativas)
        client_admin = Client()
        client_admin.login(username='admin', password='adminpassword123')
        res_ok = client_admin.post(reverse('pontuacao:diretoria_cancelar_acoes_diretor'), {
            'diretor_id': str(outro_diretor.id),
        })
        self.assertEqual(res_ok.status_code, 302)
        self.assertEqual(Pontuacao.objects.filter(criado_por=outro_diretor).count(), 0)
        # Lançamentos originais do usuário 'diretor' permanecem intactos
        self.assertEqual(self.desbravador_joao.total_pontos, 50)
        self.assertEqual(self.desbravador_beatriz.total_pontos, 100)

    def test_admin_zerar_tudo_e_restricao(self):
        User.objects.create_superuser(username='admin', password='adminpassword123')

        # Diretor não-admin não pode zerar tudo
        client_dir = Client()
        client_dir.login(username='diretor', password='diretorpassword123')
        res_forbidden = client_dir.post(reverse('pontuacao:diretoria_zerar_tudo'), {
            'confirmar_zerar': 'SIM',
        })
        self.assertEqual(res_forbidden.status_code, 403)
        self.assertGreater(Pontuacao.objects.count(), 0)

        # Usuário 'admin' zera tudo
        client_admin = Client()
        client_admin.login(username='admin', password='adminpassword123')
        res_ok = client_admin.post(reverse('pontuacao:diretoria_zerar_tudo'), {
            'confirmar_zerar': 'SIM',
        })
        self.assertEqual(res_ok.status_code, 302)
        self.assertEqual(Pontuacao.objects.count(), 0)
        self.assertEqual(self.desbravador_joao.total_pontos, 0)
        self.assertEqual(self.desbravador_beatriz.total_pontos, 0)

    def test_ranking_diretoria_resumo_unidades_e_exportacao_csv(self):
        # Adiciona um segundo desbravador ativo na unidade Águias com 20 pontos
        user_lucas = User.objects.create_user(username="lucas", password="senha123")
        desb_lucas = Desbravador.objects.create(
            nome="Lucas Lima",
            unidade=self.unidade_a,
            user=user_lucas,
            ativo=True,
        )
        Pontuacao.objects.create(desbravador=desb_lucas, pontos=20, motivo="Atividade", criado_por=self.diretoria_user)

        # Desbravador comum não pode exportar
        client_desb = Client()
        client_desb.login(username='joao', password='senha123')
        res_forbidden = client_desb.get(reverse('pontuacao:diretoria_ranking_export'))
        self.assertEqual(res_forbidden.status_code, 403)

        # Diretoria vê total e média por unidade no ranking
        client_dir = Client()
        client_dir.login(username='diretor', password='diretorpassword123')
        res_ranking = client_dir.get(reverse('pontuacao:diretoria_ranking'))
        self.assertEqual(res_ranking.status_code, 200)

        resumo = {u['nome']: u for u in res_ranking.context['resumo_unidades']}
        # Águias: João (50) + Lucas (20) = 70 pontos, 2 ativos => média 35.0 (Carlos é inativo e não conta)
        self.assertEqual(resumo['Águias']['qtd_desbravadores'], 2)
        self.assertEqual(resumo['Águias']['total_pontos'], 70)
        self.assertEqual(resumo['Águias']['media_pontos'], 35.0)
        # Falcões: Beatriz (100), 1 ativo => média 100.0
        self.assertEqual(resumo['Falcões']['qtd_desbravadores'], 1)
        self.assertEqual(resumo['Falcões']['total_pontos'], 100)
        self.assertEqual(resumo['Falcões']['media_pontos'], 100.0)

        # Exportação CSV individual
        res_csv = client_dir.get(reverse('pontuacao:diretoria_ranking_export'))
        self.assertEqual(res_csv.status_code, 200)
        self.assertIn('text/csv', res_csv['Content-Type'])
        csv_text = res_csv.content.decode('utf-8-sig')
        self.assertIn('Posição;Nome;Unidade;Pontuação', csv_text)
        self.assertIn('1º;Beatriz Santos;Falcões;100', csv_text)
        self.assertIn('2º;João Silva;Águias;50', csv_text)
        self.assertIn('3º;Lucas Lima;Águias;20', csv_text)

        # Exportação CSV por unidade
        res_csv_unid = client_dir.get(reverse('pontuacao:diretoria_ranking_export') + '?tipo=unidades')
        self.assertEqual(res_csv_unid.status_code, 200)
        csv_unid_text = res_csv_unid.content.decode('utf-8-sig')
        self.assertIn('Posição;Unidade;Qtd. Desbravadores;Pontuação Total;Média por Desbravador', csv_unid_text)
        self.assertIn('1º;Falcões;1;100;100,00', csv_unid_text)
        self.assertIn('2º;Águias;2;70;35,00', csv_unid_text)
