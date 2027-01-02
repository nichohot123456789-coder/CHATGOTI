# ACE SWAPPING PRO

Aplicativo Windows para troca de rosto em imagens e vídeos, baseado no InsightFace/inswapper.

## Recursos
- Imagem → imagem: seleciona foto-fonte e imagem de destino; salva JPG.
- Imagem → vídeo: seleciona foto-fonte e vídeo; salva MP4 e tenta preservar o áudio original.
- Novo trabalho: limpa os campos sem fechar o aplicativo.
- Cancelar: solicita interrupção do processamento.
- Cabeça + cabelo → imagem: GHOST 2.0 em CPU, com pesos instalados localmente.
- Cabeça + cabelo → vídeo: processa os quadros com o pipeline GHOST e tenta preservar o áudio original.
- Aceleração automática do face swap por GPU via DirectML quando o driver e a placa oferecem suporte; caso contrário, usa CPU.
- Interface gráfica em português.

## Requisitos de build
Windows 10/11 x64, Python 3.10 x64 para compilar e conexão com a internet na primeira execução.

Execute `build_windows.bat`. O executável será criado em `dist/ACE SWAPPING PRO/ACE SWAPPING PRO.exe`.

Também há um workflow em GitHub Actions que gera o executável e publica o resultado como artefato da execução.

## GPU e compatibilidade
O face swap tradicional (InsightFace/inswapper) tenta usar ONNX Runtime DirectML automaticamente e mantém CPU como fallback. DirectML usa DirectX 12, não exige instalar CUDA/cuDNN manualmente e suporta GPUs NVIDIA Kepler ou superiores; a GTX 1060 é dessa família. O driver NVIDIA atualizado e o runtime do Windows continuam necessários. A VRAM de 3 GB pode limitar imagens grandes e vídeos; se o DirectML não inicializar, o programa volta para CPU.

A troca de cabeça + cabelo GHOST 2.0 permanece em PyTorch CPU nesta versão. Não é correto prometer aceleração CUDA para o GHOST na GTX 1060 3 GB sem validar consumo de memória e inferência real.

## Modelos e uso responsável
O modelo `inswapper_128.onnx` é baixado na primeira execução para `%USERPROFILE%\.ace_swapping_pro\models`. O uso e a redistribuição do modelo devem respeitar os termos/licenças do respectivo fornecedor. Use somente rostos de pessoas que autorizaram o uso e identifique conteúdo sintético quando necessário.

## Referência técnica
https://github.com/ramim-kobir/Face-swap-from-video/tree/1.0.0

## Troca de cabeça e cabelo (local, CPU)

O modo **Cabeça + cabelo → imagem (CPU, local)** usa o GHOST 2.0 para transferir a cabeça inteira (incluindo cabelo e pescoço) da foto de origem para a imagem de destino.

### Instalação automática

1. Extraia todos os arquivos do pacote ACE SWAPPING PRO na mesma pasta.
2. Execute `INSTALAR_CABECA_CPU.bat`.
3. Se Python 3.10 de 64 bits não estiver instalado, o instalador baixa o instalador oficial do Python e instala automaticamente para o usuário atual.
4. O script cria um ambiente Python isolado, instala as dependências e baixa os pesos do GHOST 2.0.
5. Abra o ACE SWAPPING PRO e selecione **Cabeça + cabelo → imagem (CPU, local)**.

O ambiente virtual do GHOST fica em `%USERPROFILE%\.ace_swapping_pro\ghost-2.0\.venv`. O download dos modelos pode ocupar vários GB e exige internet na instalação inicial.

### Limitações importantes

- A GTX 1060 pode acelerar o face swap tradicional via DirectML, mas não é usada pelo GHOST nesta versão.
- O modo GHOST para vídeo pode ser muito lento em CPU e ainda requer validação em vídeos reais.
- A instalação valida os arquivos principais e importa o pipeline em CPU, mas isso não substitui um teste de inferência com uma foto real.
- A aceleração DirectML precisa ser confirmada no PC com a GTX 1060; o build de CI apenas verifica que o provedor foi empacotado. A VRAM de 3 GB pode limitar certos tamanhos de imagem/vídeo e o app mantém fallback CPU.
- A instalação pode falhar se uma dependência ou checkpoint upstream mudar. O projeto ainda precisa de teste completo no Windows antes de considerar todos os modos validados.
- Modelos e pesos de terceiros mantêm suas próprias licenças e condições de uso. Verifique-as antes de uso comercial ou redistribuição.
- Use somente imagens de pessoas que autorizaram a edição.
