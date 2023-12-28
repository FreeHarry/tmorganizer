<?xml version="1.0" encoding="utf-8"?>
<!-- *********************************************************************** -->
<!-- XSL template for TMOrganizer -->
<!-- Usage: Live and Ministry Meeting printout -->
<!-- Author: Harald Hanöfner -->
<!-- *********************************************************************** -->

<xsl:stylesheet version="1.0"
    xmlns:tmo="http://4hy.de/tmorganizer/printing"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:fo="http://www.w3.org/1999/XSL/Format"
    xmlns:str="http://exslt.org/strings"
    xmlns:dates="http://exslt.org/dates-and-times"
    xmlns:xalan="http://xml.apache.org/xalan"
    xmlns:java="xalan:java" exclude-result-prefixes="java">

  <xsl:import href="extensions.xsl"/>
  <xsl:import href="lmm-styles.xsl"/>
  <xsl:output method="xml" indent="yes"/>

  <xsl:template match="/">
    <fo:root>

      <!-- Defines the layout master -->
      <fo:layout-master-set>
        <fo:simple-page-master master-name="MasterPage"
              page-height="14.8cm" page-width="10.5cm" margin="0.8cm">
          <fo:region-body extent="0.0cm"/>
          <fo:region-after extent="4.5cm" display-align="after"/>
        </fo:simple-page-master>
      </fo:layout-master-set>

      <!-- Starts actual layout -->
      <fo:page-sequence master-reference="MasterPage">

        <!-- Page footer -->
        <fo:static-content flow-name="xsl-region-after">
          <fo:block-container xsl:use-attribute-sets="body" font-size="6pt" overflow="hidden">
            <fo:table xsl:use-attribute-sets="table">
              <fo:table-column column-width="33%"/>
              <fo:table-column column-width="34%"/>
              <fo:table-column column-width="33%"/>
              <fo:table-body>

                <!-- Assignment footnote -->
                <fo:table-row font-size="9.5pt">
                  <fo:table-cell xsl:use-attribute-sets="td" number-columns-spanned="3" padding-bottom="0.3cm">
                    <fo:block text-align="justify">
                      <fo:inline font-weight="bold">
                        <xsl:value-of select="$msg/AssignmentFootnoteP1"/>&#160;</fo:inline>
                      <fo:inline>
                        <xsl:value-of select="$msg/AssignmentFootnoteP2"/>&#160;</fo:inline>
                      <fo:inline font-weight="bold">
                        <xsl:value-of select="$msg/AssignmentFootnoteP3"/>
                      </fo:inline>
                    </fo:block>
                  </fo:table-cell>
                </fo:table-row>

                <!-- Separator line -->
                <fo:table-row>
                  <fo:table-cell xsl:use-attribute-sets="td" number-columns-spanned="3">
                    <fo:block text-align="center" space-before.optimum="3pt" space-after.optimum="3pt">
                      <fo:leader leader-pattern="rule" rule-thickness="0.7pt" leader-length="100%"/>
                    </fo:block>
                  </fo:table-cell>
                </fo:table-row>

                <!-- Footer row -->
                <fo:table-row font-weight="bold">
                  <fo:table-cell xsl:use-attribute-sets="td" wrap-option="no-wrap">
                    <fo:block>
                      <xsl:value-of select="/tmo:tmodata/tmo:project/tmo:p_congregation"/>
                    </fo:block>
                  </fo:table-cell>
                  <fo:table-cell xsl:use-attribute-sets="td" wrap-option="no-wrap">
                    <fo:block text-align="center">
                      <xsl:value-of select="str:split(/tmo:tmodata/tmo:project/tmo:p_cdt_iso, 'T')[1]"/>,&#160;<xsl:value-of select="/tmo:tmodata/tmo:project/tmo:p_cuser"/>
                    </fo:block>
                  </fo:table-cell>
                  <fo:table-cell xsl:use-attribute-sets="td" wrap-option="no-wrap">
                    <fo:block text-align="right">
                      TMOrganizer
                    </fo:block>
                  </fo:table-cell>
                </fo:table-row>

              </fo:table-body>
            </fo:table>
          </fo:block-container>
        </fo:static-content>

        <!-- Page body -->
        <fo:flow flow-name="xsl-region-body">

          <!-- Check nodes and raise an error message if there are none -->
          <xsl:variable name="nodes" select="/tmo:tmodata/tmo:meetings//tmo:node[@selected='1' and tmo:n_mtyp='1' and tmo:n_name!='']"/>
          <xsl:if test="count($nodes)=0">
            <fo:block xsl:use-attribute-sets="h1" color="red" text-align="center">
              <xsl:value-of select="$msg/NoValidData"/>
            </fo:block>
          </xsl:if>

          <!-- Iterate through all nodes -->
          <xsl:for-each select="$nodes">

            <!-- Get the current student dependent to node -->
            <xsl:variable name="fullname" select="tmo:n_name"/>
            <xsl:variable name="student" select="//tmo:students/tmo:student[tmo:s_name=$fullname]"/>

            <!-- Caption -->
            <fo:block-container xsl:use-attribute-sets="h2" font-size="16pt" height="1.8cm" overflow="hidden">
              <fo:block text-align="center">
                <xsl:value-of select="$msg/AssignmentCaption"/>
              </fo:block>
            </fo:block-container>

            <fo:block-container xsl:use-attribute-sets="body" font-size="12pt">
              <fo:table xsl:use-attribute-sets="table">
                <fo:table-column column-width="25%"/>
                <fo:table-column column-width="75%"/>
                <fo:table-body>

                  <!-- Name -->
                  <fo:table-row>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block font-weight="bold">
                        <xsl:value-of select="$msg/Name"/>
                      </fo:block>
                    </fo:table-cell>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block font-weight="bold">
                        <xsl:if test="$student/tmo:s_male='1'">
                          <xsl:attribute name="color">blue</xsl:attribute>
                        </xsl:if>
                        <xsl:if test="$student/tmo:s_female='1'">
                          <xsl:attribute name="color">DeepPink</xsl:attribute>
                        </xsl:if>
                        <xsl:value-of select="tmo:n_name"/>
                      </fo:block>
                    </fo:table-cell>
                  </fo:table-row>

                  <!-- Assistant -->
                  <fo:table-row>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block font-weight="bold">
                        <xsl:value-of select="$msg/Assistant"/>
                      </fo:block>
                    </fo:table-cell>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block>
                        <xsl:value-of select="tmo:n_assistants_full"/>
                      </fo:block>
                    </fo:table-cell>
                  </fo:table-row>

                  <!-- Date -->
                  <fo:table-row>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block font-weight="bold">
                        <xsl:value-of select="$msg/Date"/>
                      </fo:block>
                    </fo:table-cell>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block>
                        <xsl:call-template name="DateStr"/>
                      </fo:block>
                    </fo:table-cell>
                  </fo:table-row>

                  <!-- Room -->
                  <fo:table-row>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block font-weight="bold">
                        <xsl:value-of select="$msg/Room"/>
                      </fo:block>
                    </fo:table-cell>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block>
                        <xsl:if test="tmo:n_room='1'">
                          <xsl:value-of select="$msg/Room1"/>
                        </xsl:if>
                        <xsl:if test="tmo:n_room='2'">
                          <xsl:value-of select="$msg/Room2"/>
                        </xsl:if>
                        <xsl:if test="tmo:n_room='3'">
                          <xsl:value-of select="$msg/Room3"/>
                        </xsl:if>
                      </fo:block>
                    </fo:table-cell>
                  </fo:table-row>

                  <!-- Assignment title -->
                  <fo:table-row>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block font-weight="bold">
                        <xsl:value-of select="$msg/Assignment"/>
                      </fo:block>
                    </fo:table-cell>
                    <fo:table-cell xsl:use-attribute-sets="td2" padding-top="3pt" display-align="before">
                      <fo:block font-size="9pt">
                        <xsl:choose>
                          <xsl:when test="starts-with(tmo:n_index, '3')">
                            <fo:inline><xsl:value-of select="tmo:n_title"/></fo:inline>
                            <fo:inline font-size="70%" baseline-shift="20%"><xsl:value-of select="concat(' [', $msg/Number, ' ', number(substring(tmo:n_index, 3, 1))+1, ' ', $msg/Of, ' ', count(../child::*[@typ='JNode']), ']')"/></fo:inline>
                          </xsl:when>
                          <xsl:otherwise>
                            <xsl:value-of select="tmo:n_title"/>
                          </xsl:otherwise>
                        </xsl:choose>
                      </fo:block>
                    </fo:table-cell>
                  </fo:table-row>

                  <!-- Assignment scheme -->
                  <fo:table-row>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block font-weight="bold">
                        <xsl:value-of select="$msg/Scheme"/>
                      </fo:block>
                    </fo:table-cell>
                    <fo:table-cell xsl:use-attribute-sets="td2" padding-top="3pt" display-align="before">
                      <fo:block-container height="2.0cm" overflow="hidden">
                        <fo:block font-size="9pt">
                          <xsl:value-of select="tmo:n_scheme"/>
                        </fo:block>
                      </fo:block-container>
                    </fo:table-cell>
                  </fo:table-row>

                  <!-- Comment or note -->
                  <fo:table-row>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before">
                      <fo:block font-weight="bold">
                        <xsl:value-of select="$msg/Note"/>
                      </fo:block>
                    </fo:table-cell>
                    <fo:table-cell xsl:use-attribute-sets="td2" padding-top="3pt" display-align="before">
                      <fo:block font-size="9pt">
                        <xsl:if test="tmo:n_comment=''">
                          ---
                        </xsl:if>
                        <xsl:if test="tmo:n_comment!=''">
                          <xsl:value-of select="tmo:n_comment"/>
                        </xsl:if>
                      </fo:block>
                    </fo:table-cell>
                  </fo:table-row>

                  <!-- Empty row -->
                  <fo:table-row>
                    <fo:table-cell xsl:use-attribute-sets="td" number-columns-spanned="2" display-align="before" padding-bottom="0.8cm">
                      <fo:block font-weight="bold">
                      </fo:block>
                    </fo:table-cell>
                  </fo:table-row>

                  <!-- Counsel point -->
                  <fo:table-row>
                    <fo:table-cell xsl:use-attribute-sets="td2" display-align="before" number-columns-spanned="2">
                      <fo:block font-weight="bold">
                        <xsl:value-of select="$msg/CounselPoint"/>
                      </fo:block>
                      <fo:block font-size="9pt">
                        <xsl:if test="tmo:n_study!='0'">
                          <fo:inline>
                            <xsl:value-of select="tmo:n_study_id"/>
                            <xsl:if test="tmo:n_study_str!=tmo:n_study_id">
                              &#160;<xsl:value-of select="tmo:n_study_str"/>
                            </xsl:if>
                          </fo:inline>
                        </xsl:if>
                        <xsl:if test="tmo:n_study='0'">
                          <xsl:value-of select="$msg/None"/>
                        </xsl:if>
                      </fo:block>
                    </fo:table-cell>
                  </fo:table-row>

                </fo:table-body>
              </fo:table>
            </fo:block-container>

            <fo:block page-break-after="always">
            </fo:block>
          </xsl:for-each>
        </fo:flow>
      </fo:page-sequence>
    </fo:root>
  </xsl:template>

  <!-- ************************** -->
  <!-- Form local datetime string -->
  <xsl:template name="DateStr">

    <!-- Build variables -->
    <xsl:variable name="daynames" select="str:split($msg/Weekdays_short, ',')"/>
    <xsl:variable name="monthnames" select="str:split($msg/MonthsNames, ',')"/>
    <xsl:variable name="wdaynum" select="number(tmo:n_mweekdaynum)+1"/>
    <xsl:variable name="dttuple" select="str:tokenize(tmo:n_mdt_iso, '-T:')"/>

    <xsl:variable name="wday" select="$daynames[$wdaynum]"/>
    <xsl:variable name="day" select="number($dttuple[3])"/>
    <xsl:variable name="month" select="$monthnames[number($dttuple[2])]"/>
    <xsl:variable name="year" select="number($dttuple[1])"/>

    <!-- Form date string -->
    <xsl:variable name="outdt" select="$msg/DateFormat"/>
    <xsl:variable name="outdt1" select="java:replaceAll(string($outdt), '\$B', string($wday))"/>
    <xsl:variable name="outdt2" select="java:replaceAll(string($outdt1), '\$D', string($day))"/>
    <xsl:variable name="outdt3" select="java:replaceAll(string($outdt2), '\$M', string($month))"/>
    <xsl:variable name="outdt4" select="java:replaceAll(string($outdt3), '\$Y', string($year))"/>
    <xsl:value-of select="$outdt4"/>

  </xsl:template>

</xsl:stylesheet>
