const video = document.querySelector('video');
const chapters = document.querySelector('#chapters');
const buttons = [...chapters.querySelectorAll('button')];
const voice = document.querySelector('#voice');
const subtitles = document.querySelector('#subtitles');
const movie = document.querySelector('#movie');
const statusText = document.querySelector('[role="status"]');
const chinese = new URLSearchParams(location.search).get('lang') === 'zh';
const original = video.getAttribute('src');

if (chinese) {
  document.documentElement.lang = 'zh-Hans';
  document.title = '守株待兔 · GIF 工厂';
  const home = document.querySelector('#home');
  home.textContent = '← GIF 工厂';
  home.href = 'README.zh-CN.html';
  const language = document.querySelector('#language');
  language.href = 'watch.html';
  language.lang = 'ja';
  language.textContent = '日本語';
  document.querySelector('#voice-label').textContent = '旁白';
  document.querySelector('#subtitle-label').textContent = '日语字幕';
  document.querySelector('#edit').textContent = '编辑与重新导出';
  movie.textContent = '下载 MP4 ↓';
  chapters.setAttribute('aria-label', '章节');
  for (const button of buttons) {
    button.querySelector('span').textContent = button.dataset.zh;
  }
}

function updateChapter() {
  const current = buttons.findLast(button => Number(button.dataset.start) <= video.currentTime + 0.001);
  for (const button of buttons) {
    if (button === current) button.setAttribute('aria-current', 'true');
    else button.removeAttribute('aria-current');
  }
}

function play() {
  video.play().catch(error => {
    if (error.name !== 'AbortError') statusText.textContent = chinese ? '请按播放键继续。' : '再生ボタンを押してください。';
  });
}

function updateSubtitles() {
  video.textTracks[0].mode = subtitles.checked ? 'showing' : 'disabled';
}

subtitles.checked = !chinese;
updateSubtitles();
subtitles.addEventListener('change', updateSubtitles);
video.textTracks.addEventListener('change', () => {
  subtitles.checked = video.textTracks[0].mode === 'showing';
});
video.addEventListener('playing', () => { statusText.textContent = ''; });
video.addEventListener('error', () => {
  statusText.textContent = chinese ? '视频加载失败，请重试或下载 MP4。' : '読み込めません。再試行するか MP4 を保存してください。';
});
video.addEventListener('timeupdate', updateChapter);
video.addEventListener('seeked', updateChapter);
updateChapter();

let resume = null;
voice.value = 'zh';
voice.addEventListener('change', () => {
  resume ??= { time: video.currentTime, playing: !video.paused && !video.ended };
  video.src = voice.value === 'ja' ? 'story-ja.mp4' : original;
  movie.href = video.src;
});
video.addEventListener('loadedmetadata', () => {
  updateSubtitles();
  if (resume) {
    video.currentTime = resume.time;
    if (resume.playing) play();
    resume = null;
  }
});

for (const button of buttons) {
  button.addEventListener('click', () => {
    resume = null;
    video.currentTime = Number(button.dataset.start);
    play();
  });
}
