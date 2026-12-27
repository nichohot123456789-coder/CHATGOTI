# ACE SWAPPING PRO

Aplicativo Windows para troca de rosto em imagens e vídeos, baseado no InsightFace/inswapper.

## Recursos
- Imagem → imagem: seleciona foto-fonte e imagem de destino; salva JPG.
- Imagem → vídeo: seleciona foto-fonte e vídeo; salva MP4 e tenta preservar o áudio original.
- Novo trabalho: limpa os campos sem fechar o aplicativo.
- Cancelar: solicita interrupção do processamento.
- Cabeça + cabelo → imagem: GHOST 2.0 em CPU, com pesos instalados localmente.
- Cabeça + cabelo → vídeo: processa os quadros com o pipeline GHOST e tenta preservar o áudio original.
- Interface gráfica em português.

## Requisitos de build
Windows 10/11 x64, Python 3.10 x64 para compilar e conexão com a internet na primeira execução.

Execute `build_windows.bat`. O executável será criado em `dist/ACE SWAPPING PRO/ACE SWAPPING PRO.exe`.

Também há um workflow em GitHub Actions que gera o executável e publica o resultado como artefato da execução.

## GPU
A versão atual do pipeline de troca de rosto usa ONNX Runtime CPU e o GHOST 2.0 está configurado em PyTorch CPU. A GTX 1060 3 GB não é ativada automaticamente nesta versão. Isso evita falhas por falta de VRAM ou incompatibilidade de CUDA/cuDNN. Portanto, a inclusão do instalador automático do Python não significa que o processamento GPU já esteja habilitado.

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

O instalador verifica a arquitetura e a versão do Python antes de continuar. O ambiente virtual do GHOST fica em `%USERPROFILE%\.ace_swapping_pro\ghost-2.0\.venv`. O download dos modelos pode ocupar vários GB e exige internet na instalação inicial.

### Limitações importantes

- A GTX 1060 não será usada no modo GHOST desta versão. O processamento é feito pelo i5-12400F e pode demorar vários minutos por imagem.
- O modo GHOST para vídeo pode ser muito lento em CPU e ainda requer validação em vídeos reais.
- O instalador valida os arquivos principais e importa o pipeline em CPU, mas isso não substitui um teste de inferência com uma foto real.
- A instalação pode falhar se uma dependência ou checkpoint upstream mudar. O projeto ainda precisa de teste completo no Windows antes de considerar o modo validado.
- Modelos e pesos de terceiros mantêm suas próprias licenças e condições de uso. Verifique-as antes de uso comercial ou redistribuição.
- Use somente imagens de pessoas que autorizaram a edição.
