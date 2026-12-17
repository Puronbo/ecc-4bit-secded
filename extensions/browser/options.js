const $ = (id) => document.getElementById(id);
(async () => {
  const { mode } = await chrome.storage.sync.get('mode');
  if (mode) $('mode').value = mode;
})();
$('save').addEventListener('click', async () => {
  await chrome.storage.sync.set({ mode: $('mode').value });
  $('status').textContent = 'Saved.'; $('status').className='ok';
});