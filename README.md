# SNES Super Everdrive Covers editor

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**

### 🎬 Vídeo de demonstração

<p align="center">
  <a href="https://www.youtube.com/watch?v=Dq482eQA1ss">
    <img src="video.png" width="720" alt="Assistir ao vídeo: capas no SNES com firmware custom">
  </a><br>
</p>

---

## 🇧🇷 Português

Firmware custom para o **Super EverDrive (clone) de SNES** que mostra a **capa de cada jogo** ao lado da lista de
jogos, e a **SNES Cover Tools**, um programa para Windows que lê o cartão SD, encontra as capas dos seus jogos,
grava tudo no cartão e instala a firmware.

<p align="center"><img src="https://raw.githubusercontent.com/Guga-Tavinho/Tavinho-SNES-Covers/main/ferramenta.png" width="560" alt="Tela da ferramenta de capas"></p>

### O que tem de novo em relação à firmware original

| | Original | Custom |
|---|---|---|
| **Capa do jogo** | — | Capa à direita da lista, com até **120 cores** e sem tremer |
| **Formato da capa** | — | **Horizontal 128×96** ou **vertical 96×128**, escolhido **em cada jogo** |
| **Nome na lista** | `001 Secret of Ma` + tamanho/`DIR` | Só o nome do jogo (13 letras), sem número na frente |
| **Nome completo** | Só rolando com X/Y | **Barra cinza** embaixo com o nome completo (até 60 letras) |
| **Número da página** | Embaixo, à esquerda | No **canto direito** |
| **← →** (trocar página) | Mantém a linha do cursor | Vai para o **primeiro jogo da página** |
| **Tela "about"** | Créditos do fabricante | Créditos da custom + **teclas de atalho** |


| Navegador com capa vertical | Tela "about" |
|---|---|
| <img src="https://raw.githubusercontent.com/Guga-Tavinho/Tavinho-SNES-Covers/main/console_vertical.png" width="280" alt="Navegador com capa vertical"> | <img src="https://raw.githubusercontent.com/Guga-Tavinho/Tavinho-SNES-Covers/main/console_about.png" width="420" alt="Tela about"> |

O resto do console funciona como na firmware original: carregar jogos, saves (SRAM), opções, update de OS etc.

### Requisitos

- **Windows 10 ou 11 (64 bits)** para a ferramenta. Não precisa instalar nada (nem Python). A internet só é
  necessária para baixar a firmware e as capas online.
- Um **Super EverDrive clone de SNES**. A firmware foi feita a partir do **OS v12** desse cartucho.

### Download

- **SNES Cover Tools:** baixe o **`SNES-Cover-Tools.exe`** nas [*Releases*](https://github.com/Guga-Tavinho/Tavinho-SNES-Covers/releases). É um arquivo só: não precisa
  instalar, é só abrir. O programa está em português, inglês e espanhol.
- **Firmware:** a própria SNES Cover Tools baixa e copia para o cartão a versão mais recente. Se preferir fazer à
  mão, baixe o `os-capas-….smc` da release de firmware mais recente, nas [*Releases*](https://github.com/Guga-Tavinho/Tavinho-SNES-Covers/releases), e copie para a raiz
  do cartão.

> O Windows pode mostrar "O Windows protegeu o computador" (programa novo, sem assinatura digital). Clique em
> **Mais informações → Executar assim mesmo**.

### Como usar

A ferramenta tem o mesmo jeito das ferramentas de capas de Mega Drive e Master System: escolha o cartão SD no topo
da janela e use as páginas do menu à esquerda.

**1. Instalar a firmware (só uma vez)**
1. Em **Instalar firmware**, clique em **Instalar no cartão**. O programa baixa a firmware da release mais recente
   e copia para a raiz do cartão.
2. Coloque o cartão no Super EverDrive, ligue o console e vá em **toolbox → update os**.
3. Escolha o arquivo **`os-capas-….smc`**, aperte **Start** e confirme com **B (YES)**.
4. Espere terminar (step1, step2, step3); o console reinicia sozinho.

Depois disso, para mudar ou acrescentar capas, é só gravar de novo: não precisa reinstalar a firmware.

**2. Colocar as capas** (página **Meus jogos**)
- A lista mostra os jogos do cartão (`.sfc`, `.smc`, `.fig`, `.swc`, inclusive em subpastas) e quais já têm capa.
- **Buscar capas online:** baixa as capas da pasta [`covers`](covers) deste repositório, pelo nome do jogo.
- **Buscar capas localmente:** usa as imagens de uma pasta do seu computador (**PNG, JPG, BMP, GIF ou WEBP**).
  O nome da imagem deve ser parecido com o da ROM (ex.: `Super Metroid (Japan, USA).png`); a ferramenta associa
  sozinha mesmo com pequenas diferenças (região, versão, `(Rev 1)`, `[!]`…).
- **Escolher capa…** ou **Buscar online…:** escolhe a capa de um jogo só.
- A prévia mostra a **tela do SNES** com a capa já convertida, igual à da TV. Clique nela para ampliar.

**3. Ajustar cada capa** (botão **Ajustar capa…**)

| Opção | O que faz |
|---|---|
| **Formato** | Horizontal 128×96 (caixas americanas) ou vertical 96×128 (caixas japonesas/europeias). |
| **Enquadramento** | **Recortar** (preenche a capa), **esticar**, **caber** (com bordas pretas) ou **manual** (arraste o quadro amarelo; a roda do mouse aproxima/afasta). |
| **Nitidez** (10–200%) | Realça contornos e letras ao reduzir a imagem. O padrão é 70%. |

O formato padrão das capas sem ajuste próprio fica em **Gravar no cartão**.

**4. Gravar** (página **Gravar no cartão**)
1. Clique em **Gravar capas no cartão**. Todas as capas vão para um arquivo só, `SEVD\COVERS.BIN`; o arquivo antigo
   fica guardado na pasta de relatórios.
2. Coloque o cartão no Super EverDrive e navegue pelos jogos.

Na mesma página:
- A tabela mostra cada pasta com os jogos e itens que ela tem, e avisa quando passa de 200 itens.
- **Organizar jogos…** separa os jogos de uma pasta em subpastas por letra (`0-9`, `A`, `B`… ou `A-B`, `C-D`…).
  Cada jogo vai junto com o seu save (`.srm`), e a capa continua valendo.
- **Apagar capas sem jogo** tira do `COVERS.BIN` as capas de jogos que não estão mais no cartão.
- Em **Meus jogos** também dá para **excluir todas as capas** e **exportar a lista de jogos sem capa**.

**5. Ordem alfabética**

O OS do Super EverDrive ordena a lista só pelas **2 primeiras letras** do nome, e jogos com o mesmo começo
(vários "Super …") ficavam fora de ordem. A opção **Deixar jogos em ordem alfabética no cartão** (já marcada) grava os
arquivos numa ordem calculada para o console mostrar a lista em **ordem alfabética completa**, com as pastas
primeiro, sem precisar do FatSorter.
- Os arquivos só mudam de lugar dentro do cartão: nada é apagado nem copiado.
- Funciona em cartões **FAT32** (ou FAT16), o formato que o EverDrive usa.
- Se o cartão for retirado no meio, na próxima vez o programa avisa e devolve os arquivos para o lugar.

As capas e escolhas ficam guardadas no PC, em `%LOCALAPPDATA%\SNES-Cover-Tools`.

### Teclas no navegador

| Tecla | Ação |
|---|---|
| **B** | Abrir pasta |
| **← →** | Página anterior / próxima (vai para o topo da página) |
| **A** | Voltar |
| **X / Y** | Rolar o nome longo na lista |
| **Start** | Selecionar arquivo / pasta |

### Limitações

- **Até 4.000 capas** por cartão (**3.851** se houver alguma capa vertical).
- **Até 200 itens por pasta** (limite do OS original do cartucho).
- **Sem acentos:** a fonte do console não tem letras acentuadas; elas aparecem como espaço.
- **Ordem da lista:** o OS original ordena só pelas **2 primeiras letras**. A SNES Cover Tools grava os
  arquivos numa ordem que faz a lista sair em ordem alfabética completa (veja acima).
- Na lista o nome aparece com **13 letras**; na barra, até **60 letras**.
- A capa é encontrada pelo **nome do arquivo da ROM**. Se você renomear uma ROM, grave as capas de novo.
  ROMs com o mesmo nome em pastas diferentes usam a mesma capa.
- Feita e testada para o **Super EverDrive clone com OS v12**. Outras versões/modelos não foram testados.

### Segurança

- A firmware é instalada pelo **"update os" original** do próprio console e só grava a área do OS principal.
  O **reserve OS** (sistema de recuperação) **nunca é alterado**.
- **Se algo der errado:** ligue o console **segurando X + A** para entrar no *reserve OS* e reinstale a
  firmware original (`os-v12.smc`) por **toolbox → update os**.
- Guarde uma cópia da firmware original do seu cartucho.

### Créditos

- Custom firmware e ferramenta: **Tavinho Games** —
  [Instagram](https://www.instagram.com/tavinho.games) ·
  [GitHub](https://github.com/Guga-Tavinho) ·
  [YouTube](https://www.youtube.com/@tavinho-games)

---

