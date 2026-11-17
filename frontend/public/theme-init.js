;(function () {
  var theme = 'dark'

  try {
    var user = JSON.parse(window.localStorage.getItem('user') || 'null')
    var identifier = user && user.id != null && user.id !== '' ? user.id : user && user.username

    if (identifier != null && identifier !== '') {
      var storedTheme = window.localStorage.getItem('ias-pc:user-theme:' + identifier)
      theme = storedTheme === 'light' ? 'light' : 'dark'
    }
  } catch (error) {
    theme = 'dark'
  }

  document.documentElement.setAttribute('data-theme', theme)

  var colorSchemeMeta = document.querySelector('meta[name="color-scheme"]')

  if (colorSchemeMeta) {
    colorSchemeMeta.setAttribute('content', theme)
  }
})()
