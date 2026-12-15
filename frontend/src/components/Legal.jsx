import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useRouteSeo } from '../utils/seo'
import { useLocalTranscription } from '../utils/features'

// Informations que seul l'exploitant peut donner. Tant qu'une ligne vaut null, la page
// n'affiche pas la phrase correspondante : on ne publie rien qu'on n'a pas vérifié.
// À renseigner avant la fusion, puis à mettre à jour la date « Last updated » ci-dessous.
const HOSTING = {
  // Qui exploite MemoMind (ex. 'MemoMind is run by <name>, <status>, based in <country>.')
  operator: 'MemoMind is run by Alan Bouo, as a sole proprietorship (entreprise individuelle).',
  // Où sont la base de données et le serveur d'application (ex. 'in France, at <host>')
  appServer: 'Hosted by Hetzner, in Germany (European Union).',
  // Où est le serveur de transcription (ex. 'at the operator\'s home in France')
  transcriptionServer: 'Located in Spain (European Union).',
  // Garanties pour les envois hors Union européenne, fournisseur par fournisseur
  // (ex. 'Anthropic: standard contractual clauses and a data processing agreement.')
  transfers: "Anthropic, AssemblyAI, Resend, Google, Apple and Expo are companies based in the United States. The terms of Anthropic, AssemblyAI and Resend include a data processing agreement with the European Commission's standard contractual clauses; Resend is also certified under the EU-US Data Privacy Framework, and Anthropic's terms forbid it to train its models on what we send. We have not signed a separate agreement with Expo, which delivers the notifications, nor with Google and Apple, which only verify your sign-in.",
  // true seulement si un contrat de sous-traitance est réellement proposé aux organisations
  dpaOnRequest: false,
}

function Legal() {
  useRouteSeo('/privacy')
  const local = useLocalTranscription()
  return (
    <div className="min-h-screen flex flex-col bg-gray-100">
      {/* Header */}
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <Link to="/" className="flex items-center gap-3 hover:opacity-80 transition-opacity">
              <img src="/logo.png" alt="MemoMind" className="w-9 h-9" />
              <div>
                <p className="text-lg font-bold text-gray-900">MemoMind</p>
                <p className="text-xs text-gray-500">Chat with your voice memos</p>
              </div>
            </Link>
            
            <Link 
              to="/"
              className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-gray-700 hover:text-gray-900 transition-colors"
            >
              <ArrowLeft className="w-4 h-4" />
              Back to Home
            </Link>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 px-4 py-12">
        <div className="max-w-3xl mx-auto">
          <div className="bg-white rounded-xl shadow-sm p-8">
            <h1 className="text-3xl font-bold text-gray-900 mb-2">Privacy Policy</h1>
            <p className="text-sm text-gray-500 mb-8">Last updated: December 2026</p>

            <div className="prose prose-gray max-w-none">
              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Overview</h2>
                <p className="text-gray-600 mb-4">
                  MemoMind ("we", "our", or "us") is committed to protecting your privacy. This Privacy Policy explains how we collect, use, and safeguard your information when you use our audio transcription service.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Audio File Handling</h2>
                <div className="bg-green-50 border border-green-200 rounded-lg p-4 mb-4">
                  <p className="text-green-800 font-medium">
                    🔒 Your audio files are automatically and permanently deleted immediately after transcription is complete.
                  </p>
                </div>
                <p className="text-gray-600 mb-4">
                  We do not store, retain, or archive any audio files you upload. Once your transcription is processed:
                </p>
                <ul className="list-disc list-inside text-gray-600 space-y-2 mb-4">
                  <li>The original audio file is permanently deleted from our servers</li>
                  <li>Any temporary copies created during processing are also deleted</li>
                  <li>We have no ability to recover or access your audio after deletion</li>
                </ul>
                <p className="text-gray-600 mb-4">
                  {local ? (
                    <>Your audio is transcribed on servers we run ourselves, not by an outside transcription provider. If our transcription server is unavailable, your recording waits for it, for about an hour at most, and is then deleted. You can instead allow AssemblyAI as a backup in your web settings; this is off by default.</>
                  ) : (
                    <>During transcription the audio is sent to AssemblyAI (see Third-Party Services).</>
                  )}{' '}In the mobile app, recordings you make can also be kept on your own device, and only there: they are never uploaded except when you choose to transcribe them, and you can turn this off or delete them at any time in the app.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Where Your Data Goes</h2>
                <p className="text-gray-600 mb-4">
                  One line per kind of data: where it goes and how long it stays. This describes a registered account; a guest has no account and nothing is kept (see below).
                </p>
                <div className="overflow-x-auto mb-4">
                  <table className="w-full text-sm text-left text-gray-600 border border-gray-200">
                    <thead className="bg-gray-50 text-gray-900">
                      <tr>
                        <th className="p-3 border-b border-gray-200">Data</th>
                        <th className="p-3 border-b border-gray-200">Where it goes</th>
                        <th className="p-3 border-b border-gray-200">How long it stays</th>
                      </tr>
                    </thead>
                    <tbody className="align-top">
                      <tr className="border-b border-gray-200">
                        <td className="p-3"><strong>Audio of a recording</strong></td>
                        <td className="p-3">{local ? 'Our application server, then our own transcription server. Not sent to anyone else, unless you turned on the AssemblyAI backup.' : 'Our application server, then AssemblyAI.'}</td>
                        <td className="p-3">Deleted when the transcription ends{local && '; if our transcription server is down, for about an hour at most'}. We have no copy.</td>
                      </tr>
                      <tr className="border-b border-gray-200">
                        <td className="p-3"><strong>Audio of the live assistant</strong></td>
                        <td className="p-3">{local ? 'Our transcription server, a few seconds at a time. The text that was heard is sent to Anthropic, which suggests what to say.' : 'Not available.'}</td>
                        <td className="p-3">Deleted as soon as each piece is transcribed.</td>
                      </tr>
                      <tr className="border-b border-gray-200">
                        <td className="p-3"><strong>Transcript text</strong></td>
                        <td className="p-3">Our database. Also sent to Anthropic for the AI chat, and for the title, summary and word suggestions (you can turn those last three off in your settings).</td>
                        <td className="p-3">Until you delete it or your account. Live conversations are saved only if you choose to.</td>
                      </tr>
                      <tr className="border-b border-gray-200">
                        <td className="p-3"><strong>Chat messages</strong></td>
                        <td className="p-3">Our database, and Anthropic to answer you.</td>
                        <td className="p-3">Until you delete them or your account.</td>
                      </tr>
                      <tr>
                        <td className="p-3"><strong>Email address</strong></td>
                        <td className="p-3">Our database, and Resend to send your sign-in code.</td>
                        <td className="p-3">Until you delete your account.</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <p className="text-gray-600">
                  So: your <strong>voice</strong> is not kept anywhere, but the <strong>text</strong> of what you said is, and some of it
                  goes to Anthropic when you use the AI features.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Data We Collect</h2>
                
                <h3 className="text-lg font-medium text-gray-800 mt-4 mb-2">For Registered Users</h3>
                <ul className="list-disc list-inside text-gray-600 space-y-2 mb-4">
                  <li><strong>Account information:</strong> Your email address. You sign in with a one-time code sent to that address, or with Google or Apple; we do not receive a Google or Apple password, only the verified email address.</li>
                  <li><strong>Transcripts:</strong> Text content of your transcriptions (not audio), with their title, AI-generated summary, tags and speaker names</li>
                  <li><strong>Chat history:</strong> Your conversations with the AI about transcripts</li>
                  <li><strong>Settings:</strong> Your preferences and customizations</li>
                  <li><strong>Notification token:</strong> If you turn on notifications in the mobile app, an identifier of your device used to tell you when a transcription is finished</li>
                </ul>

                <h3 className="text-lg font-medium text-gray-800 mt-4 mb-2">Stored Only On Your Device</h3>
                <ul className="list-disc list-inside text-gray-600 space-y-2 mb-4">
                  <li>Audio recordings you chose to keep, and the markers you placed while recording. They are never synchronized to our servers.</li>
                </ul>

                <h3 className="text-lg font-medium text-gray-800 mt-4 mb-2">For Guest Users</h3>
                <ul className="list-disc list-inside text-gray-600 space-y-2 mb-4">
                  <li>No account and no personal information is collected</li>
                  <li>{local ? 'Your audio is transcribed on our own servers' : 'Your audio is sent to AssemblyAI to be transcribed'}, and your messages and the transcript text are sent to Anthropic if you use the chat; we do not store the transcript</li>
                  <li>Transcripts are not stored after your session ends, unless you create an account right after: the transcript you just made is then saved to your new account</li>
                  <li>No cookies or tracking beyond essential functionality</li>
                </ul>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">How We Use Your Data</h2>
                <p className="text-gray-600 mb-4">We use your information solely to:</p>
                <ul className="list-disc list-inside text-gray-600 space-y-2 mb-4">
                  <li>Provide the transcription service</li>
                  <li>Save your transcripts for future access (registered users only)</li>
                  <li>Enable AI chat functionality about your transcripts</li>
                  <li>Give your transcripts a title and a short summary, and suggest words that may have been misheard (you can turn this off in your settings)</li>
                  <li>Send you a sign-in code, and a notification when a transcription is finished if you enabled them</li>
                  <li>Maintain and improve our service</li>
                </ul>
                <p className="text-gray-600">
                  We do <strong>not</strong> sell, share, or use your data for advertising purposes.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Third-Party Services</h2>
                <p className="text-gray-600 mb-4">We use the following third-party services to provide our functionality:</p>
                <ul className="list-disc list-inside text-gray-600 space-y-2 mb-4">
                  <li><strong>AssemblyAI:</strong> {local ? 'Only if you turned on the backup option, to transcribe your audio while our own server is unavailable.' : 'For audio transcription processing'}</li>
                  <li><strong>Anthropic:</strong> For the AI chat, and for the automatic title, summary and suggested word corrections. The transcript text and your chat messages are sent to it.</li>
                  <li><strong>Resend:</strong> To email you your sign-in code. It receives your email address.</li>
                  <li><strong>Google and Apple:</strong> If you choose to sign in with them, to verify your identity.</li>
                  <li><strong>Expo, Apple and Google push services:</strong> To deliver notifications to your device. They receive your device token and the notification text, which includes the name of the transcript.</li>
                </ul>
                <p className="text-gray-600">
                  These services process your data according to their respective privacy policies. Audio sent for transcription is subject to AssemblyAI's data handling practices. The mobile app asks for your consent before your audio or text is first sent to an AI service, and you can withdraw it in the app's preferences.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Hosting and Transfers</h2>
                <p className="text-gray-600 mb-4">
                  Who receives what, and when. Nothing is sent to a provider unless the feature in the second column is used.
                </p>
                <div className="overflow-x-auto mb-4">
                  <table className="w-full text-sm text-left text-gray-600 border border-gray-200">
                    <thead className="bg-gray-50 text-gray-900">
                      <tr>
                        <th className="p-3 border-b border-gray-200">Provider</th>
                        <th className="p-3 border-b border-gray-200">What it receives</th>
                        <th className="p-3 border-b border-gray-200">When</th>
                      </tr>
                    </thead>
                    <tbody className="align-top">
                      <tr className="border-b border-gray-200">
                        <td className="p-3"><strong>Anthropic</strong></td>
                        <td className="p-3">Transcript text and chat messages. Never audio.</td>
                        <td className="p-3">AI chat; automatic title, summary and word suggestions (these last three can be turned off in your settings); live assistant.</td>
                      </tr>
                      <tr className="border-b border-gray-200">
                        <td className="p-3"><strong>AssemblyAI</strong></td>
                        <td className="p-3">The audio of the recording.</td>
                        <td className="p-3">{local ? 'Only if you turned on the backup option and our transcription server is unavailable.' : 'Every time you transcribe a recording.'}</td>
                      </tr>
                      <tr className="border-b border-gray-200">
                        <td className="p-3"><strong>Resend</strong></td>
                        <td className="p-3">Your email address.</td>
                        <td className="p-3">Each time a sign-in code is sent.</td>
                      </tr>
                      <tr className="border-b border-gray-200">
                        <td className="p-3"><strong>Google, Apple</strong></td>
                        <td className="p-3">Your sign-in request, and they tell us your verified email address.</td>
                        <td className="p-3">Only if you sign in with them.</td>
                      </tr>
                      <tr>
                        <td className="p-3"><strong>Expo, Apple, Google push</strong></td>
                        <td className="p-3">Your device token and the notification text, which includes the name of the transcript.</td>
                        <td className="p-3">Only if you turned notifications on in the mobile app.</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                {HOSTING.operator && <p className="text-gray-600 mb-3">{HOSTING.operator}</p>}
                {HOSTING.appServer && <p className="text-gray-600 mb-3"><strong>Application and database:</strong> {HOSTING.appServer}</p>}
                {local && HOSTING.transcriptionServer && <p className="text-gray-600 mb-3"><strong>Transcription server:</strong> {HOSTING.transcriptionServer}</p>}
                {HOSTING.transfers && <p className="text-gray-600 mb-3"><strong>Transfers outside the European Union:</strong> {HOSTING.transfers}</p>}
                <h3 className="text-base font-semibold text-gray-900 mt-5 mb-2">People who appear in a recording</h3>
                <p className="text-gray-600 mb-3">
                  A recording can contain the voice and the words of other people. If you record them, you are the one who decides
                  to do so and who should tell them, and obtain their agreement where the law requires it. MemoMind keeps the text
                  of what they said, and you can delete it at any time (see Your Rights).
                </p>
                <h3 className="text-base font-semibold text-gray-900 mt-5 mb-2">Using MemoMind for an organisation</h3>
                <p className="text-gray-600">
                  If your organisation asks its people to use MemoMind, the organisation is responsible for that use
                  and should check that the providers above suit its own data rules.
                  {HOSTING.dpaOnRequest
                    ? ' A data processing agreement is available on request: see Contact.'
                    : ''}
                  {' '}The code is public, so you can also run your own copy.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Data Security</h2>
                <p className="text-gray-600 mb-4">We implement appropriate security measures including:</p>
                <ul className="list-disc list-inside text-gray-600 space-y-2 mb-4">
                  <li>Encrypted data transmission (HTTPS)</li>
                  <li>Short-lived, single-use sign-in codes, stored only in hashed form</li>
                  <li>JWT-based authentication</li>
                  <li>Regular security updates</li>
                </ul>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Your Rights</h2>
                <p className="text-gray-600 mb-4">You have the right to:</p>
                <ul className="list-disc list-inside text-gray-600 space-y-2 mb-4">
                  <li><strong>Access:</strong> View all your stored data</li>
                  <li><strong>Export:</strong> Download all your transcripts</li>
                  <li><strong>Delete:</strong> Permanently delete your account and all associated data</li>
                  <li><strong>Modify:</strong> Rename your transcripts and speakers, and change your settings</li>
                  <li><strong>Withdraw consent:</strong> Stop AI processing and notifications from the app's preferences</li>
                </ul>
                <p className="text-gray-600">
                  These options are available in your account settings.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Data Retention</h2>
                <ul className="list-disc list-inside text-gray-600 space-y-2 mb-4">
                  <li><strong>Audio files:</strong> Deleted immediately after processing{local && '. If our transcription server is unavailable, kept until it can be processed, for about an hour at most'}</li>
                  <li><strong>Transcripts, summaries and chat history:</strong> Retained until you delete them or your account</li>
                  <li><strong>Notification token:</strong> Retained until you turn notifications off, sign out, or delete your account</li>
                  <li><strong>Sign-in codes:</strong> Valid for a few minutes, then unusable</li>
                  <li><strong>Account data:</strong> Retained until you delete your account</li>
                </ul>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Check It Yourself</h2>
                <p className="text-gray-600 mb-4">
                  MemoMind's source code is public, under the GNU Affero General Public License. You do not have to take our word for what happens to your audio:
                </p>
                <ul className="list-disc list-inside text-gray-600 space-y-2 mb-4">
                  <li>
                    <a href="https://github.com/alanbouo/memomind/tree/main/stt_server" className="text-primary-800 hover:underline" target="_blank" rel="noopener noreferrer">stt_server/</a>
                    {' '}is the whole transcription server (two short files, about 140 lines): the audio is written to a temporary file, transcribed, and the file is removed. The only thing it logs is how long a transcription took, never what was said.
                  </li>
                  <li>
                    <a href="https://github.com/alanbouo/memomind/blob/main/api/app.py" className="text-primary-800 hover:underline" target="_blank" rel="noopener noreferrer">api/app.py</a>
                    {' '}deletes the uploaded audio when the transcription ends, whether it succeeded or failed (look for <code>run_transcription</code>), and clears anything a restart left behind when it starts.
                  </li>
                  <li>You can run your own copy of MemoMind on your own machines, so that nothing goes through ours.</li>
                </ul>
                <p className="text-gray-600">
                  Reading the code shows what it does. It cannot show that our server runs exactly this code, so this is a way to check our claims, not a substitute for trusting us.
                </p>
              </section>

              <section className="mb-8">
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Contact</h2>
                <p className="text-gray-600">
                  For any privacy-related questions or concerns, please contact us at{' '}
                  <a href="https://alanbouo.com/contact" className="text-primary-800 dark:text-primary-400 hover:underline" target="_blank" rel="noopener noreferrer">
                    alanbouo.com/contact
                  </a>
                </p>
              </section>

              <section>
                <h2 className="text-xl font-semibold text-gray-900 mb-3">Changes to This Policy</h2>
                <p className="text-gray-600">
                  We may update this Privacy Policy from time to time. We will notify users of any material changes by updating the "Last updated" date at the top of this page.
                </p>
              </section>
            </div>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="bg-white border-t border-gray-200 py-4">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4 text-sm text-gray-500">
            <div className="flex items-center gap-2">
              <span className="font-medium text-gray-700">MemoMind</span>
              <span>|</span>
              <span>© 2026 <a href="https://alanbouo.com" className="text-primary-800 dark:text-primary-400 hover:underline">alanbouo.com</a></span>
            </div>
            <div className="flex items-center gap-4">
              <a href="https://alanbouo.com/about" target="_blank" rel="noopener noreferrer" className="hover:text-gray-700">About</a>
              <a href="https://alanbouo.com/contact" target="_blank" rel="noopener noreferrer" className="hover:text-gray-700">Contact</a>
              <a href="https://github.com/alanbouo/memomind" target="_blank" rel="noopener noreferrer" className="hover:text-gray-700">GitHub</a>
            </div>
          </div>
        </div>
      </footer>
    </div>
  )
}

export default Legal
